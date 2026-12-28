from __future__ import annotations

import os
import random
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from frontierchip.contract import (
    FAKE_DEV_VERIFIER_DIGEST,
    release_spec,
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
    reducer: str = "mean",
    n_boot: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float | None, float | None]:
    by_block_task: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for payload in receipts:
        by_block_task[str(payload["block_id"])][str(payload["task_id"])].append(
            float(payload["score"]) * 100.0
        )
    blocks: list[tuple[float, int]] = []
    for _block_id, task_map in sorted(by_block_task.items()):
        if reducer == "best":
            task_vals = [max(vals) for _, vals in sorted(task_map.items())]
        else:
            task_vals = [sum(vals) / len(vals) for _, vals in sorted(task_map.items())]
        blocks.append((sum(task_vals), len(task_vals)))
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
    attempts_per_task: int = 1,
    n_boot: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in receipts:
        by_task[str(r["task_id"])].append(r)

    unique_task_count = len(by_task)
    attempt_count = len(receipts)
    passed_task_count = sum(
        1 for items in by_task.values() if any(bool(r["passed"]) for r in items)
    )
    passed_attempt_count = sum(1 for r in receipts if r["passed"])
    blocks = len({r["block_id"] for r in receipts})
    denom_tasks = expected_tasks if expected_tasks is not None else unique_task_count
    expected_attempts = expected_tasks * attempts_per_task if expected_tasks is not None else None

    if denom_tasks:
        mean_score = round(
            sum(
                sum(float(r["score"]) for r in items) / attempts_per_task
                for items in by_task.values()
            )
            / denom_tasks,
            6,
        )
        best_at_k_score = round(
            sum(max(float(r["score"]) for r in items) for items in by_task.values()) / denom_tasks,
            6,
        )
        pass_at_1_pct = round(
            100.0
            * sum(
                sum(1 for r in items if r["passed"]) / attempts_per_task
                for items in by_task.values()
            )
            / denom_tasks,
            1,
        )
        pass_at_k_pct = round(100.0 * passed_task_count / denom_tasks, 1)
    else:
        mean_score = 0.0
        best_at_k_score = 0.0
        pass_at_1_pct = 0.0
        pass_at_k_pct = 0.0

    mean_points = round(mean_score * 100.0, 2)
    best_at_k_points = round(best_at_k_score * 100.0, 2)
    present_mean_score = (
        round(
            sum(sum(float(r["score"]) for r in items) / len(items) for items in by_task.values())
            / unique_task_count,
            6,
        )
        if unique_task_count
        else 0.0
    )
    present_best_at_k_score = (
        round(
            sum(max(float(r["score"]) for r in items) for items in by_task.values())
            / unique_task_count,
            6,
        )
        if unique_task_count
        else 0.0
    )
    is_complete = expected_tasks is None or (
        unique_task_count == expected_tasks
        and all(len(items) == attempts_per_task for items in by_task.values())
    )
    if is_complete:
        ci_low, ci_high = _block_bootstrap_ci_points(
            receipts, reducer="mean", n_boot=n_boot, seed=seed
        )
        best_ci_low, best_ci_high = _block_bootstrap_ci_points(
            receipts, reducer="best", n_boot=n_boot, seed=seed
        )
        ci_informative = ci_low is not None and blocks >= 2
    else:
        ci_low, ci_high = None, None
        best_ci_low, best_ci_high = None, None
        ci_informative = False
    return {
        "task_count": unique_task_count,
        "expected_tasks": expected_tasks,
        "attempts_per_task": attempts_per_task,
        "attempt_count": attempt_count,
        "expected_attempts": expected_attempts,
        "blocks_covered": blocks,
        "passed_count": passed_task_count,
        "failed_count": unique_task_count - passed_task_count,
        "passed_attempt_count": passed_attempt_count,
        "failed_attempt_count": attempt_count - passed_attempt_count,
        "pass_rate_pct": pass_at_k_pct,
        "pass_at_1_pct": pass_at_1_pct,
        "pass_at_k_pct": pass_at_k_pct,
        "mean_score": mean_score,
        "mean_points": mean_points,
        "mean_at_k_score": mean_score,
        "mean_at_k_points": mean_points,
        "best_at_k_score": best_at_k_score,
        "best_at_k_points": best_at_k_points,
        "present_mean_score": present_mean_score,
        "present_mean_points": round(present_mean_score * 100.0, 2),
        "present_best_at_k_score": present_best_at_k_score,
        "present_best_at_k_points": round(present_best_at_k_score * 100.0, 2),
        "ci95_low_points": ci_low,
        "ci95_high_points": ci_high,
        "best_at_k_ci95_low_points": best_ci_low,
        "best_at_k_ci95_high_points": best_ci_high,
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

    release = benchmark_release or release_versions[0]
    spec = release_spec(release)
    if spec is None:
        raise SummarizeError(f"this CLI doesn't know how many public tasks release {release!r} has")
    public_count = spec.public_task_count
    private_count = spec.private_task_count
    active_objectives = spec.objectives
    expected_k = spec.attempts_per_task

    seen_payload_hashes: set[str] = set()
    by_task: dict[str, list[VerificationResult]] = defaultdict(list)
    by_task_attempt: dict[tuple[str, str], list[VerificationResult]] = defaultdict(list)
    task_identity: dict[str, tuple[str, str]] = {}
    for _path, res in verified:
        if res.payload_sha256 in seen_payload_hashes:
            raise SummarizeError(f"duplicate identical receipt detected: {res.payload_sha256}")
        seen_payload_hashes.add(res.payload_sha256)
        tid = str(res.payload["task_id"])
        identity = (str(res.payload["block_id"]), str(res.payload["objective"]))
        if tid in task_identity and task_identity[tid] != identity:
            raise SummarizeError(
                f"inconsistent block_id/objective across attempts for task {tid!r}"
            )
        task_identity[tid] = identity
        by_task[tid].append(res)
        if expected_k > 1:
            att = res.payload.get("attempt_id")
            if not isinstance(att, str) or not att.strip():
                raise SummarizeError(f"receipt for {tid} missing non-empty attempt_id")
            by_task_attempt[(tid, att)].append(res)

    if expected_k == 1:
        duplicates = sorted(task for task, items in by_task.items() if len(items) > 1)
        if duplicates:
            raise SummarizeError(f"duplicate receipts for task(s): {', '.join(duplicates)}")
    else:
        dup_attempts = sorted(
            f"{tid}/{att}" for (tid, att), items in by_task_attempt.items() if len(items) > 1
        )
        if dup_attempts:
            raise SummarizeError(
                f"duplicate receipts for (task_id, attempt_id): {', '.join(dup_attempts)}"
            )
        too_many = sorted(task for task, items in by_task.items() if len(items) > expected_k)
        if too_many:
            raise SummarizeError(
                f"too many attempts for task(s) (max {expected_k}): {', '.join(too_many)}"
            )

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

    public_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for payload in public_payloads:
        public_by_task[str(payload["task_id"])].append(payload)
    complete = len(public_by_task) == public_count and all(
        len(items) == expected_k for items in public_by_task.values()
    )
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
            if expected_k == 1:
                raise SummarizeError(
                    f"--strict requires all {public_count} public receipts of {release}, "
                    f"found {len(public_payloads)}"
                )
            raise SummarizeError(
                f"--strict requires all {public_count} public tasks x {expected_k} attempts "
                f"({public_count * expected_k} receipts) of {release}, "
                f"found {len(public_payloads)} receipts across {len(public_by_task)} tasks"
            )
        if verified_cert is None:
            raise SummarizeError(
                "--strict requires a signed Run Certificate (run_certificate.json or --certificate)"
            )
        if expected_k == 1:
            if not verified_cert.payload.get("single_attempt_policy"):
                raise SummarizeError(
                    "--strict requires a single_attempt_policy=true Run Certificate"
                )
        else:
            if verified_cert.payload.get("single_attempt_policy"):
                raise SummarizeError(
                    f"--strict requires single_attempt_policy=false Run Certificate for "
                    f"{release} (k={expected_k})"
                )
            cert_k = verified_cert.payload.get("attempts_per_task")
            if cert_k != expected_k:
                raise SummarizeError(
                    f"--strict requires attempts_per_task={expected_k} for {release}, "
                    f"got {cert_k!r}"
                )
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
        if expected_k == 1:
            cert_map: dict[Any, tuple[str, bool, int]] = {
                str(e["task_id"]): (
                    str(e["receipt_sha256"]),
                    bool(e["passed"]),
                    int(e["score_ticks"]),
                )
                for e in cp["receipt_digests"]
            }
            pub_map: dict[Any, tuple[str, bool, int]] = {
                str(res.payload["task_id"]): (
                    res.payload_sha256,
                    bool(res.payload["passed"]),
                    int(res.payload["score_ticks"]),
                )
                for res in public_results
            }
        else:
            cert_map = {
                (str(e["task_id"]), str(e["attempt_id"])): (
                    str(e["receipt_sha256"]),
                    bool(e["passed"]),
                    int(e["score_ticks"]),
                )
                for e in cp["receipt_digests"]
            }
            pub_map = {
                (str(res.payload["task_id"]), str(res.payload["attempt_id"])): (
                    res.payload_sha256,
                    bool(res.payload["passed"]),
                    int(res.payload["score_ticks"]),
                )
                for res in public_results
            }
        if cert_map != pub_map:
            raise SummarizeError(
                "Run Certificate receipt_digests do not match verified public receipts"
            )
        if public_by_task:
            local_pub_mean = sum(
                sum(int(p["score_ticks"]) for p in items) / (1000.0 * len(items))
                for items in public_by_task.values()
            ) / len(public_by_task)
            if abs(float(cp["public_30_mean_score"]) - local_pub_mean) > 1e-5:
                raise SummarizeError(
                    "Run Certificate public_30_mean_score disagrees with verified public receipts"
                )

    if verified_cert is not None:
        cert_class = str(verified_cert.payload["certification_class"])
        mode = "certified_official" if cert_class == "official" else "certified_self_reported"
        certificate_summary: dict[str, Any] | None = {
            "certificate_id": verified_cert.payload["certificate_id"],
            "run_id": verified_cert.payload["run_id"],
            "certification_class": cert_class,
            "single_attempt_policy": verified_cert.payload["single_attempt_policy"],
            "attempts_per_task": verified_cert.payload.get("attempts_per_task"),
            "mean_score": float(verified_cert.payload["mean_score"]),
            "mean_points": float(verified_cert.payload["mean_points"]),
            "dedup_hit_count": verified_cert.payload["dedup_hit_count"],
            "prior_org_submissions_on_run_tasks": verified_cert.payload[
                "prior_org_submissions_on_run_tasks"
            ],
            "cleared_public_attempts": verified_cert.payload.get("cleared_public_attempts", 0),
            "cleared_private_attempts": verified_cert.payload.get("cleared_private_attempts", 0),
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
            expected_tasks=public_count // len(active_objectives),
            attempts_per_task=expected_k,
            n_boot=n_boot,
            seed=seed,
        )
        for obj in active_objectives
    }
    failed_gates = dict(
        sorted(Counter(p["failed_gate"] for p in public_payloads if not p["passed"]).items())
    )

    receipt_digests = [
        {
            "task_id": res.payload["task_id"],
            "attempt_id": res.payload.get("attempt_id"),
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
            key=lambda item: (
                str(item.payload["task_id"]),
                str(item.payload.get("attempt_id") or ""),
            ),
        )
    ]

    private_15_summary: dict[str, Any] | None = None
    cert_priv = (
        verified_cert.payload.get("private_15_summary")
        if verified_cert is not None and verified_cert.payload.get("split") == "all"
        else None
    )
    if private_results:
        if verified_cert is not None and not isinstance(cert_priv, dict):
            raise SummarizeError(
                "local private receipts present, but Run Certificate has no private_15_summary"
            )
        priv_payloads = [res.payload for res in private_results]
        priv_stats = _group_stats(
            priv_payloads,
            expected_tasks=private_count,
            attempts_per_task=expected_k,
            n_boot=n_boot,
            seed=seed,
        )
        priv_task_count = int(priv_stats["task_count"])
        priv_passed = int(priv_stats["passed_count"])
        priv_present_mean = float(priv_stats["present_mean_score"])
        priv_set_hash = sha256_prefixed(
            canonical_json_bytes(
                {"receipt_sha256s": sorted(res.payload_sha256 for res in private_results)}
            )
        )
        private_15_summary = {
            "task_count": priv_task_count,
            "expected_tasks": private_count,
            "attempt_count": len(priv_payloads),
            "expected_attempts": private_count * expected_k,
            "blocks_covered": int(priv_stats["blocks_covered"]),
            "passed_count": priv_passed,
            "passed_attempt_count": int(priv_stats["passed_attempt_count"]),
            "mean_score": float(priv_stats["mean_score"]),
            "mean_points": float(priv_stats["mean_points"]),
            "present_mean_score": priv_present_mean,
            "present_mean_points": float(priv_stats["present_mean_points"]),
            "best_at_k_score": float(priv_stats["best_at_k_score"]),
            "best_at_k_points": float(priv_stats["best_at_k_points"]),
            "present_best_at_k_score": float(priv_stats["present_best_at_k_score"]),
            "present_best_at_k_points": float(priv_stats["present_best_at_k_points"]),
            "pass_rate_pct": float(priv_stats["pass_rate_pct"]),
            "pass_at_1_pct": float(priv_stats["pass_at_1_pct"]),
            "pass_at_k_pct": float(priv_stats["pass_at_k_pct"]),
            "ci95_low_points": priv_stats["ci95_low_points"],
            "ci95_high_points": priv_stats["ci95_high_points"],
            "best_at_k_ci95_low_points": priv_stats["best_at_k_ci95_low_points"],
            "best_at_k_ci95_high_points": priv_stats["best_at_k_ci95_high_points"],
            "ci95_informative": bool(priv_stats["ci95_informative"]),
            "receipt_set_sha256": priv_set_hash,
        }
        if isinstance(cert_priv, dict):
            if (
                cert_priv["task_count"] != priv_task_count
                or cert_priv["passed_count"] != priv_passed
                or (
                    cert_priv.get("attempt_count") is not None
                    and cert_priv["attempt_count"] != len(priv_payloads)
                )
                or (
                    cert_priv.get("passed_attempts_count") is not None
                    and cert_priv["passed_attempts_count"]
                    != int(priv_stats["passed_attempt_count"])
                )
            ):
                raise SummarizeError(
                    "Run Certificate private_15_summary disagrees with local private receipts"
                )
            if str(cert_priv["receipt_set_sha256"]) != priv_set_hash:
                raise SummarizeError(
                    "Run Certificate private_15_summary.receipt_set_sha256 disagrees with "
                    "local private receipts"
                )
            if abs(float(cert_priv["mean_score"]) - priv_present_mean) > 1e-5:
                raise SummarizeError(
                    "Run Certificate private_15_summary.mean_score disagrees with "
                    "local private receipts"
                )
            priv_present_best = float(priv_stats["present_best_at_k_score"])
            if (
                cert_priv.get("best_at_k_score") is not None
                and abs(float(cert_priv["best_at_k_score"]) - priv_present_best) > 1e-5
            ):
                raise SummarizeError(
                    "Run Certificate private_15_summary.best_at_k_score disagrees with "
                    "local private receipts"
                )
            if (
                cert_priv.get("best_at_k_points") is not None
                and abs(float(cert_priv["best_at_k_points"]) - priv_present_best * 100.0) > 0.01
            ):
                raise SummarizeError(
                    "Run Certificate private_15_summary.best_at_k_points disagrees with "
                    "local private receipts"
                )
            priv_by_task_local: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for p in priv_payloads:
                priv_by_task_local[str(p["task_id"])].append(p)
            priv_present_p1 = round(
                100.0
                * sum(
                    sum(1 for item in items if item["passed"]) / len(items)
                    for items in priv_by_task_local.values()
                )
                / priv_task_count,
                1,
            )
            priv_present_pk = round(100.0 * priv_passed / priv_task_count, 1)
            if (
                cert_priv.get("pass_at_1_pct") is not None
                and abs(float(cert_priv["pass_at_1_pct"]) - priv_present_p1) > 0.1
            ):
                raise SummarizeError(
                    "Run Certificate private_15_summary.pass_at_1_pct disagrees with "
                    "local private receipts"
                )
            if (
                cert_priv.get("pass_at_k_pct") is not None
                and abs(float(cert_priv["pass_at_k_pct"]) - priv_present_pk) > 0.1
            ):
                raise SummarizeError(
                    "Run Certificate private_15_summary.pass_at_k_pct disagrees with "
                    "local private receipts"
                )
    elif isinstance(cert_priv, dict):
        private_15_summary = {
            "task_count": int(cert_priv["task_count"]),
            "passed_count": int(cert_priv["passed_count"]),
            "mean_score": float(cert_priv["mean_score"]),
            "mean_points": float(cert_priv["mean_points"]),
            "receipt_set_sha256": str(cert_priv["receipt_set_sha256"]),
        }
        if cert_priv.get("attempt_count") is not None:
            private_15_summary["attempt_count"] = int(cert_priv["attempt_count"])
        if cert_priv.get("passed_attempts_count") is not None:
            private_15_summary["passed_attempt_count"] = int(cert_priv["passed_attempts_count"])
        for float_key in (
            "best_at_k_score",
            "best_at_k_points",
            "pass_at_1_pct",
            "pass_at_k_pct",
        ):
            if cert_priv.get(float_key) is not None:
                private_15_summary[float_key] = float(cert_priv[float_key])

    all_stats = (
        _group_stats(
            all_payloads,
            expected_tasks=public_count + private_count,
            attempts_per_task=expected_k,
            n_boot=n_boot,
            seed=seed,
        )
        if public_payloads and private_results
        else None
    )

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
        "objectives": list(active_objectives),
        "attempts_per_task": expected_k,
        "org_ids": org_ids,
        "model_labels": model_labels,
        "run_ids": run_ids,
        "verified_receipt_count": len(verified),
        "public_count": len(public_by_task),
        "public_task_count": public_count,
        "public_attempt_count": len(public_payloads),
        "expected_public_attempts": public_count * expected_k,
        "private_15_receipt_count": len(private_results),
        "private_15_count": (
            int(private_15_summary["task_count"]) if private_15_summary is not None else 0
        ),
        "private_15_task_count": private_count,
        "complete": complete,
        "dedup_hit_count": sum(1 for p in all_payloads if p["dedup_hit"]),
        "bootstrap": {"resamples": n_boot, "seed": seed},
        "public": _group_stats(
            public_payloads,
            expected_tasks=public_count,
            attempts_per_task=expected_k,
            n_boot=n_boot,
            seed=seed,
        ),
        "all": all_stats,
        "private_15_summary": private_15_summary,
        "per_objective": per_objective,
        "failed_gates": failed_gates,
        "receipt_digests": receipt_digests,
    }


def format_summary_table(summary: dict[str, Any]) -> str:
    pub = summary["public"]
    k = int(summary.get("attempts_per_task", 1))
    status = "COMPLETE" if summary["complete"] else "PARTIAL"
    if k > 1:
        exp_att = summary.get("expected_public_attempts", summary["public_task_count"] * k)
        got_att = summary.get("public_attempt_count", pub.get("attempt_count", pub["task_count"]))
        status_tag = (
            f"{status} ({pub['task_count']}/{summary['public_task_count']} tasks, "
            f"{got_att}/{exp_att} attempts, k={k})"
        )
    else:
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
    obj_rows = [(obj, stats) for obj, stats in summary["per_objective"].items()]
    rows = [("public", pub), *obj_rows]
    if isinstance(summary.get("all"), dict):
        rows.append(("all", summary["all"]))
    if k > 1:
        lines.append(
            f"  Group       Mean@{k}   Best@{k}   95% CI (pts)       Blocks   "
            f"Pass@1   Pass@{k}   Attempts"
        )
        lines.append(
            "  ----------  ------   ------   ----------------   ------   ------   ------   --------"
        )
        for label, st in rows:
            if label not in ("public", "all") and st["task_count"] == 0:
                continue
            ci = (
                f"[{st['ci95_low_points']:5.2f}, {st['ci95_high_points']:5.2f}]"
                if st["ci95_informative"]
                else "n/a"
            )
            lines.append(
                f"  {label:<10}  {st['mean_points']:6.2f}   {st['best_at_k_points']:6.2f}   "
                f"{ci:<16}   {st['blocks_covered']:>6}   "
                f"{st['pass_at_1_pct']:>5.1f}%   {st['pass_at_k_pct']:>5.1f}%   "
                f"{st['attempt_count']:>8}"
            )
    else:
        lines.append(
            "  Group       Points   Mean Score   95% CI (pts)       Blocks   "
            "Passed / Total   Pass Rate"
        )
        lines.append(
            "  ----------  ------   ----------   ----------------   ------   "
            "--------------   ---------"
        )
        for label, st in rows:
            if label not in ("public", "all") and st["task_count"] == 0:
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
    priv = summary.get("private_15_summary")
    if isinstance(priv, dict):
        lines.append("")
        priv_label = "Private-15" if k == 1 else "Private"
        priv_line = (
            f"  {priv_label}: {priv['mean_points']:.2f} pts "
            f"({priv['passed_count']}/{priv['task_count']} tasks passed"
        )
        if priv.get("attempt_count") is not None:
            priv_line += f", {priv['attempt_count']} attempts"
        priv_line += ")"
        lines.append(priv_line)
        cert_info = summary.get("certificate")
        if (
            summary.get("all") is None
            and isinstance(cert_info, dict)
            and "mean_points" in cert_info
        ):
            lines.append(f"  Certified Combined: {cert_info['mean_points']:.2f} pts")
    if summary["failed_gates"]:
        gates_str = ", ".join(f"{k}={v}" for k, v in summary["failed_gates"].items())
        lines.append("")
        lines.append(f"  Failed gates: {gates_str}")
    return "\n".join(lines)
