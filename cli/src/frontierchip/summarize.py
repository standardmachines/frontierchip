from __future__ import annotations

import os
import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from frontierchip.contract import (
    FAKE_DEV_VERIFIER_DIGEST,
    OBJECTIVES,
    PUBLIC_TASK_COUNTS,
    minor_version,
)
from frontierchip.crypto import (
    ReceiptVerificationError,
    VerificationResult,
    VerifyingKeyEntry,
    canonical_json_bytes,
    sha256_prefixed,
    verify_receipt_file,
)

BOOTSTRAP_RESAMPLES = 2000
BOOTSTRAP_SEED = 2026


class SummarizeError(ValueError):
    pass


def discover_receipt_files(receipts_dir: Path) -> list[Path]:
    if receipts_dir.is_symlink() or not receipts_dir.is_dir():
        raise SummarizeError(f"receipts_dir must be a real directory: {receipts_dir}")
    found: list[Path] = []
    for dirname, dirs, files in os.walk(receipts_dir):
        current = Path(dirname)
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in {"agent", "user-agent", ".git"} and not (current / d).is_symlink()
        )
        for name in sorted(files):
            if name == "receipt.json" or name.endswith(".receipt.json"):
                path = current / name
                if path.is_symlink():
                    raise SummarizeError(f"refusing symlinked receipt: {path}")
                found.append(path)
    return sorted(found)


def _block_bootstrap_ci_points(
    receipts: list[dict[str, Any]],
    *,
    n_boot: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float | None, float | None]:
    groups: dict[str, list[float]] = defaultdict(list)
    for payload in receipts:
        groups[str(payload["block_id"])].append(float(payload["score"]) * 100.0)
    blocks = [(sum(vals), len(vals)) for _, vals in sorted(groups.items())]
    n = len(blocks)
    if n == 0:
        return None, None
    if n == 1:
        mean = round(blocks[0][0] / blocks[0][1], 2)
        return mean, mean
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_boot):
        total = 0.0
        count = 0
        for _ in range(n):
            subtotal, size = blocks[rng.randrange(n)]
            total += subtotal
            count += size
        means.append(round(total / count, 2))
    means.sort()
    return means[n_boot // 40], means[-1 - n_boot // 40]


def _group_stats(
    receipts: list[dict[str, Any]],
    *,
    expected_tasks: int | None = None,
    n_boot: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    count = len(receipts)
    passed = sum(1 for r in receipts if r["passed"])
    blocks = len({r["block_id"] for r in receipts})
    denom = expected_tasks if expected_tasks is not None else count
    mean_score = round(sum(float(r["score"]) for r in receipts) / denom, 6) if denom else 0.0
    mean_points = round(mean_score * 100.0, 2)
    present_mean_score = (
        round(sum(float(r["score"]) for r in receipts) / count, 6) if count else 0.0
    )
    is_complete = expected_tasks is None or count == expected_tasks
    if is_complete:
        ci_low, ci_high = _block_bootstrap_ci_points(receipts, n_boot=n_boot, seed=seed)
        ci_informative = ci_low is not None and blocks >= 2
    else:
        ci_low, ci_high = None, None
        ci_informative = False
    return {
        "task_count": count,
        "expected_tasks": expected_tasks,
        "blocks_covered": blocks,
        "passed_count": passed,
        "failed_count": count - passed,
        "pass_rate_pct": round((100.0 * passed / denom), 1) if denom else 0.0,
        "mean_score": mean_score,
        "mean_points": mean_points,
        "present_mean_score": present_mean_score,
        "present_mean_points": round(present_mean_score * 100.0, 2),
        "ci95_low_points": ci_low,
        "ci95_high_points": ci_high,
        "ci95_informative": ci_informative,
    }


def summarize_receipts_dir(
    receipts_dir: Path,
    keys: Sequence[VerifyingKeyEntry],
    *,
    trust_source: str = "explicit",
    pinned: bool = False,
    strict: bool = False,
    certificate_path: Path | None = None,
    n_boot: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    paths = discover_receipt_files(receipts_dir)
    if not paths:
        raise SummarizeError(f"no receipt.json files found under {receipts_dir}")

    verified: list[tuple[Path, VerificationResult]] = []
    failures: list[dict[str, str]] = []
    for path in paths:
        try:
            res = verify_receipt_file(
                path,
                keys,
                expected_kind="receipt",
                trust_source=trust_source,
                pinned=pinned,
            )
            verified.append((path, res))
        except ReceiptVerificationError as exc:
            failures.append({"path": str(path), "error": str(exc)})

    if failures:
        first = failures[0]
        raise SummarizeError(
            f"{len(failures)} receipt(s) failed offline verification "
            f"(first: {first['path']}: {first['error']})"
        )

    by_task: dict[str, list[VerificationResult]] = defaultdict(list)
    for _path, res in verified:
        by_task[str(res.payload["task_id"])].append(res)

    duplicates = sorted(task for task, items in by_task.items() if len(items) > 1)
    if duplicates:
        raise SummarizeError(f"duplicate receipts for task(s): {', '.join(duplicates)}")

    verifier_digests = sorted({str(res.payload["verifier_digest"]) for _p, res in verified})
    release_versions = sorted({str(res.payload["release_version"]) for _p, res in verified})
    benchmark_releases = sorted(
        {
            str(res.payload.get("benchmark_release") or res.payload["release_version"])
            for _p, res in verified
        }
    )
    task_corpus_versions = sorted(
        {res.payload.get("task_corpus_version") for _p, res in verified},
        key=lambda v: "" if v is None else str(v),
    )
    compat_profiles = sorted(
        {res.payload.get("compat_profile") for _p, res in verified},
        key=lambda v: "" if v is None else str(v),
    )
    judge_versions = sorted(
        {res.payload.get("judge_version") for _p, res in verified},
        key=lambda v: "" if v is None else str(v),
    )
    if len(verifier_digests) > 1:
        raise SummarizeError(
            f"receipts span multiple verifier digests: {', '.join(verifier_digests)}"
        )
    if len(release_versions) > 1:
        raise SummarizeError(
            f"receipts span multiple release versions: {', '.join(release_versions)}"
        )
    if len(benchmark_releases) > 1:
        raise SummarizeError(
            f"receipts span multiple benchmark_release tracks: {', '.join(benchmark_releases)}"
        )
    if len(task_corpus_versions) > 1:
        raise SummarizeError(
            "receipts span multiple task_corpus_version values: "
            + ", ".join(str(v) for v in task_corpus_versions)
        )
    if len(compat_profiles) > 1:
        raise SummarizeError(
            "receipts span multiple compat_profile values: "
            + ", ".join(str(v) for v in compat_profiles)
        )
    if len(judge_versions) > 1:
        raise SummarizeError(
            "receipts span multiple judge_version values: "
            + ", ".join(str(v) for v in judge_versions)
        )
    benchmark_release = benchmark_releases[0]
    task_corpus_version = task_corpus_versions[0]
    compat_profile = compat_profiles[0]
    judge_version = judge_versions[0]

    org_ids = sorted({str(res.payload["org_id"]) for _p, res in verified})
    model_labels = sorted(
        {str(res.payload["model_label"]) for _p, res in verified if res.payload.get("model_label")}
    )
    run_ids = sorted(
        {str(res.payload["run_id"]) for _p, res in verified if res.payload.get("run_id")}
    )

    public_results = [res for _p, res in verified if res.payload["split"] == "public"]
    public_payloads = [res.payload for res in public_results]
    private_results = [res for _p, res in verified if res.payload["split"] == "private"]
    all_payloads = [res.payload for _p, res in verified]

    resolved_cert_path = certificate_path
    if resolved_cert_path is None:
        default_cert = receipts_dir / "run_certificate.json"
        if default_cert.is_file() and not default_cert.is_symlink():
            resolved_cert_path = default_cert

    verified_cert: VerificationResult | None = None
    if resolved_cert_path is not None:
        try:
            verified_cert = verify_receipt_file(
                resolved_cert_path,
                keys,
                expected_kind="run_certificate",
                trust_source=trust_source,
                pinned=pinned,
            )
        except ReceiptVerificationError as exc:
            raise SummarizeError(
                f"Run Certificate failed offline verification ({resolved_cert_path}): {exc}"
            ) from exc

    release = benchmark_release or release_versions[0]
    public_count = PUBLIC_TASK_COUNTS.get(minor_version(release) or "")
    if public_count is None:
        raise SummarizeError(f"this CLI doesn't know how many public tasks release {release!r} has")
    complete = len(public_payloads) == public_count
    if strict:
        if len(org_ids) != 1:
            raise SummarizeError(
                f"--strict requires receipts from a single org_id, found: {', '.join(org_ids)}"
            )
        raw_models = {p.get("model_label") for p in all_payloads}
        if len(raw_models) != 1 or None in raw_models or "" in raw_models:
            raise SummarizeError(
                "--strict requires all receipts to share one non-empty model_label"
            )
        raw_runs = {p.get("run_id") for p in all_payloads}
        if len(raw_runs) != 1 or None in raw_runs:
            raise SummarizeError(
                "--strict requires all receipts to belong to one non-null run_id "
                "(standalone receipts cannot be summarized with --strict)"
            )
        if verifier_digests[0] == FAKE_DEV_VERIFIER_DIGEST:
            raise SummarizeError(
                f"--strict rejects non-production verifier_digest ({FAKE_DEV_VERIFIER_DIGEST!r})"
            )
        if not complete:
            raise SummarizeError(
                f"--strict requires all {public_count} public receipts of {release}, "
                f"found {len(public_payloads)}"
            )
        if verified_cert is None:
            raise SummarizeError(
                "--strict requires a signed Run Certificate (run_certificate.json or --certificate)"
            )
        if not verified_cert.payload.get("single_attempt_policy"):
            raise SummarizeError("--strict requires a single_attempt_policy=true Run Certificate")
        if verified_cert.payload.get("certification_class") != "official":
            raise SummarizeError(
                "--strict requires certification_class='official' "
                f"(got {verified_cert.payload.get('certification_class')!r})"
            )

    if verified_cert is not None:
        cp = verified_cert.payload
        if cp["verifier_digest"] != verifier_digests[0]:
            raise SummarizeError("Run Certificate verifier_digest disagrees with receipts")
        if cp["release_version"] != release_versions[0]:
            raise SummarizeError("Run Certificate release_version disagrees with receipts")
        cert_bench_rel = str(cp.get("benchmark_release") or cp["release_version"])
        if cert_bench_rel != benchmark_release:
            raise SummarizeError(
                f"Run Certificate benchmark_release ({cert_bench_rel!r}) disagrees with "
                f"receipts ({benchmark_release!r})"
            )
        if cp.get("task_corpus_version") != task_corpus_version:
            raise SummarizeError(
                f"Run Certificate task_corpus_version ({cp.get('task_corpus_version')!r}) "
                f"disagrees with receipts ({task_corpus_version!r})"
            )
        if cp.get("compat_profile") != compat_profile:
            raise SummarizeError(
                f"Run Certificate compat_profile ({cp.get('compat_profile')!r}) "
                f"disagrees with receipts ({compat_profile!r})"
            )
        if cp.get("judge_version") != judge_version:
            raise SummarizeError(
                f"Run Certificate judge_version ({cp.get('judge_version')!r}) "
                f"disagrees with receipts ({judge_version!r})"
            )
        if len(org_ids) != 1 or cp["org_id"] != org_ids[0]:
            raise SummarizeError("Run Certificate org_id disagrees with receipts")
        if len(model_labels) != 1 or cp["model_label"] != model_labels[0]:
            raise SummarizeError("Run Certificate model_label disagrees with receipts")
        raw_runs = {p.get("run_id") for p in all_payloads}
        if raw_runs != {cp["run_id"]}:
            raise SummarizeError("Run Certificate run_id disagrees with receipts")
        cert_map = {str(e["task_id"]): str(e["receipt_sha256"]) for e in cp["receipt_digests"]}
        pub_map = {str(res.payload["task_id"]): res.payload_sha256 for res in public_results}
        if cert_map != pub_map:
            raise SummarizeError(
                "Run Certificate receipt_digests do not match verified public receipts"
            )

    if verified_cert is not None:
        cert_class = str(verified_cert.payload["certification_class"])
        mode = "certified_official" if cert_class == "official" else "certified_self_reported"
        certificate_summary: dict[str, Any] | None = {
            "certificate_id": verified_cert.payload["certificate_id"],
            "run_id": verified_cert.payload["run_id"],
            "certification_class": cert_class,
            "single_attempt_policy": verified_cert.payload["single_attempt_policy"],
            "dedup_hit_count": verified_cert.payload["dedup_hit_count"],
            "prior_org_submissions_on_run_tasks": verified_cert.payload[
                "prior_org_submissions_on_run_tasks"
            ],
            "cleared_public_attempts": verified_cert.payload.get("cleared_public_attempts", 0),
            "org_run_count": verified_cert.payload["org_run_count"],
            "total_attempts": verified_cert.payload["total_attempts"],
            "max_attempts_per_task": verified_cert.payload["max_attempts_per_task"],
            "roster_sha256": verified_cert.payload["roster_sha256"],
            "operator_voided_count": verified_cert.payload["operator_voided_count"],
            "benchmark_release": verified_cert.payload.get("benchmark_release"),
            "task_corpus_version": verified_cert.payload.get("task_corpus_version"),
            "judge_version": verified_cert.payload.get("judge_version"),
            "compat_profile": verified_cert.payload.get("compat_profile"),
            "certificate_sha256": verified_cert.document_sha256,
        }
    else:
        mode = "standalone_unverified_run"
        certificate_summary = None

    per_objective = {
        obj: _group_stats(
            [p for p in public_payloads if p["objective"] == obj],
            expected_tasks=public_count // len(OBJECTIVES),
            n_boot=n_boot,
            seed=seed,
        )
        for obj in OBJECTIVES
    }
    failed_gates = dict(
        sorted(Counter(p["failed_gate"] for p in public_payloads if not p["passed"]).items())
    )

    receipt_digests = [
        {
            "task_id": res.payload["task_id"],
            "block_id": res.payload["block_id"],
            "objective": res.payload["objective"],
            "split": res.payload["split"],
            "submission_id": res.payload["submission_id"],
            "receipt_id": res.payload["receipt_id"],
            "artifact_sha256": res.payload["artifact_sha256"],
            "receipt_sha256": res.payload_sha256,
            "passed": res.payload["passed"],
            "failed_gate": res.payload["failed_gate"],
            "score_ticks": res.payload["score_ticks"],
            "score": res.payload["score"],
            "points": res.payload["points"],
            "dedup_hit": res.payload["dedup_hit"],
        }
        for res in sorted(
            public_results,
            key=lambda item: str(item.payload["task_id"]),
        )
    ]

    private_15_summary: dict[str, Any] | None = None
    cert_priv = (
        verified_cert.payload.get("private_15_summary")
        if verified_cert is not None and verified_cert.payload.get("split") == "all"
        else None
    )
    if private_results:
        priv_payloads = [res.payload for res in private_results]
        priv_count = len(priv_payloads)
        priv_passed = sum(1 for p in priv_payloads if p["passed"])
        priv_mean_score = round(sum(float(p["score"]) for p in priv_payloads) / priv_count, 6)
        priv_set_hash = sha256_prefixed(
            canonical_json_bytes(
                {"receipt_sha256s": sorted(res.payload_sha256 for res in private_results)}
            )
        )
        private_15_summary = {
            "task_count": priv_count,
            "passed_count": priv_passed,
            "mean_score": priv_mean_score,
            "mean_points": round(priv_mean_score * 100.0, 2),
            "receipt_set_sha256": priv_set_hash,
        }
        if isinstance(cert_priv, dict) and (
            cert_priv["task_count"] != priv_count or cert_priv["passed_count"] != priv_passed
        ):
            raise SummarizeError(
                "Run Certificate private_15_summary disagrees with local private receipts"
            )
    elif isinstance(cert_priv, dict):
        private_15_summary = {
            "task_count": int(cert_priv["task_count"]),
            "passed_count": int(cert_priv["passed_count"]),
            "mean_score": float(cert_priv["mean_score"]),
            "mean_points": float(cert_priv["mean_points"]),
            "receipt_set_sha256": str(cert_priv["receipt_set_sha256"]),
        }

    return {
        "schema_version": "fc-leaderboard-summary-v1",
        "mode": mode,
        "certificate": certificate_summary,
        "trust_source": trust_source,
        "pinned": pinned,
        "warning": (
            None
            if pinned
            else f"UNPINNED TRUST ANCHOR: receipts verified against {trust_source}, "
            "not bundled production keys"
        ),
        "release_version": release_versions[0],
        "benchmark_release": benchmark_release,
        "task_corpus_version": task_corpus_version,
        "judge_version": judge_version,
        "compat_profile": compat_profile,
        "verifier_digest": verifier_digests[0],
        "org_ids": org_ids,
        "model_labels": model_labels,
        "run_ids": run_ids,
        "verified_receipt_count": len(verified),
        "public_count": len(public_payloads),
        "public_task_count": public_count,
        "private_15_receipt_count": len(private_results),
        "private_15_count": (
            int(private_15_summary["task_count"]) if private_15_summary is not None else 0
        ),
        "complete": complete,
        "dedup_hit_count": sum(1 for p in all_payloads if p["dedup_hit"]),
        "bootstrap": {"resamples": n_boot, "seed": seed},
        "public": _group_stats(
            public_payloads,
            expected_tasks=public_count,
            n_boot=n_boot,
            seed=seed,
        ),
        "private_15_summary": private_15_summary,
        "per_objective": per_objective,
        "failed_gates": failed_gates,
        "receipt_digests": receipt_digests,
    }


def format_summary_table(summary: dict[str, Any]) -> str:
    pub = summary["public"]
    status = "COMPLETE" if summary["complete"] else "PARTIAL"
    status_tag = f"{status} ({pub['task_count']}/{summary['public_task_count']})"
    trust_str = "PINNED" if summary["pinned"] else f"UNPINNED ({summary['trust_source']})"
    lines = [
        f"FrontierChip Verified Summary [{status_tag}]",
        f"  Mode:     {summary['mode']}",
        f"  Release:  {summary['release_version']}",
        f"  Verifier: {summary['verifier_digest']}",
        f"  Trust:    {trust_str}",
    ]
    if summary.get("warning"):
        lines.append(f"  WARNING:  {summary['warning']}")
    if summary.get("model_labels"):
        lines.append(f"  Models:   {', '.join(summary['model_labels'])}")
    if summary.get("run_ids"):
        lines.append(f"  Runs:     {', '.join(summary['run_ids'])}")
    lines.append("")
    lines.append(
        "  Group       Points   Mean Score   95% CI (pts)       Blocks   Passed / Total   Pass Rate"
    )
    lines.append(
        "  ----------  ------   ----------   ----------------   ------   --------------   ---------"
    )
    rows = [("public", pub), *[(obj, summary["per_objective"][obj]) for obj in OBJECTIVES]]
    for label, st in rows:
        if label != "public" and st["task_count"] == 0:
            continue
        ci = (
            f"[{st['ci95_low_points']:5.2f}, {st['ci95_high_points']:5.2f}]"
            if st["ci95_informative"]
            else "n/a"
        )
        passed_col = f"{st['passed_count']:>6} / {st['task_count']:<6}"
        lines.append(
            f"  {label:<10}  {st['mean_points']:6.2f}   {st['mean_score']:10.4f}   "
            f"{ci:<16}   {st['blocks_covered']:>6}   {passed_col}   "
            f"{st['pass_rate_pct']:>7.1f}%"
        )
    if summary["failed_gates"]:
        gates_str = ", ".join(f"{k}={v}" for k, v in summary["failed_gates"].items())
        lines.append("")
        lines.append(f"  Failed gates: {gates_str}")
    return "\n".join(lines)
