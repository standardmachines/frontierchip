#!/usr/bin/env python3
"""Report exploratory scores or validate a complete Public-30 run against a manifest."""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path

from score_evidence import (
    OBJECTIVES,
    Manifest,
    Record,
    TaskResult,
    decode,
    digest,
    discover_trial_dirs,
    identifier,
    metric_ticks,
    parse_trial,
    read_record,
    record,
    require,
    sha256,
)

PDKS = ("gf180mcuD", "sky130hd", "ihp-sg13g2", "nangate45", "asap7")
DEFAULT_INDEX = Path(__file__).resolve().parent.parent / "index.json"
RESAMPLES = 2000
SEED = 2026


def score_from_metrics(
    objective: str,
    *,
    a0_um2: float | None = None,
    e0_pj_per_work: float | None = None,
    fmax0_mhz: float | None = None,
    area_um2: float | None = None,
    energy_per_work_pj: float | None = None,
    fmax_mhz: float | None = None,
) -> float:
    """Convert the verifier's exact thousandths to public points."""
    bounds = {"a0": a0_um2, "e0": e0_pj_per_work, "fmax0": fmax0_mhz}
    metrics = {
        "footprint_um2": area_um2,
        "energy_per_work_pj": energy_per_work_pj,
        "frequency_mhz": fmax_mhz,
    }
    return metric_ticks(objective, bounds, metrics) / 10


def load_catalog(index_path: Path) -> tuple[Record, Record, Record]:
    """Join the release catalog to the sealed verifier identities."""
    index_path = index_path.resolve()
    data = index_path.read_bytes()
    doc = record(decode(data), "catalog")
    identity = {
        "catalog_sha256": sha256(data),
        "release": doc.get("release"),
        "environment_commit": doc.get("environment_commit"),
    }
    for key, value in identity.items():
        if value is not None or index_path == DEFAULT_INDEX:
            identifier(value, key)
    blocks = {identifier(b["id"], "block"): b for b in doc["blocks"]}
    tasks = {identifier(t["task_id"], "task"): t for t in doc["tasks"]}
    require(
        len(blocks) == len(doc["blocks"]) and len(tasks) == len(doc["tasks"]) > 0,
        "duplicate or empty catalog",
    )
    released = index_path == DEFAULT_INDEX
    if released:
        require(
            len(blocks) == 30 and tasks.keys() == {f"{b}-{o}" for b in blocks for o in OBJECTIVES},
            "incomplete Public-30 catalog",
        )
    for name, task in tasks.items():
        block = blocks[task["block_id"]]
        require(task["objective"] in OBJECTIVES and block["pdk"] in PDKS, f"unknown group for {name}")
        if released:
            require(
                name == f"{task['block_id']}-{task['objective']}" and task["pdk"] == block["pdk"],
                f"inconsistent metadata for {name}",
            )
            image = doc["images"]["verifier"]
            task["environment_id"] = digest(image.split("@")[1])
            config = read_record(
                index_path.parent / "tasks" / name / "tests/frontierchip-physical.json"
            )
            for key in ("task_id", "objective", "package_id", "calibration_id", "calibration"):
                require(config[key] == task[key], f"inconsistent catalog {key} for {name}")
            require(
                config["settings"]["verifier_image"] == image
                and config["environment_commit"] == doc["environment_commit"],
                f"inconsistent verifier for {name}",
            )
            task["config"] = config
    return blocks, tasks, identity


def _points(total: int, count: int) -> float:
    return float(round(Fraction(total, 10 * count), 2))


def block_clustered_bootstrap_ci(
    results: list[TaskResult], *, n_boot: int = RESAMPLES, seed: int = SEED
) -> tuple[float | None, float | None]:
    """Resample whole blocks and weight each included task equally."""
    require(n_boot >= 2, "at least two bootstrap resamples required")
    groups = defaultdict(list)
    for item in results:
        if item.ticks is not None:
            groups[item.block_id].append(item.ticks)
    blocks = [(sum(ticks), len(ticks)) for _, ticks in sorted(groups.items())]
    n = len(blocks)
    if n == 0:
        return None, None
    if n == 1:
        mean = _points(*blocks[0])
        return mean, mean

    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        total = count = 0
        for _ in range(n):
            subtotal, size = blocks[rng.randrange(n)]
            total += subtotal
            count += size
        means.append(_points(total, count))
    means.sort()
    return means[n_boot // 40], means[-1 - n_boot // 40]


def summarize(
    results: list[TaskResult],
    tasks: Record,
    *,
    n_boot: int = RESAMPLES,
    seed: int = SEED,
    manifest: Manifest | None = None,
    strict: bool = False,
) -> Record:
    """Reject ambiguous trials before computing any means or intervals."""
    counts = Counter(item.task_id for item in results if item.task_id in tasks)
    duplicates = sorted(task for task, count in counts.items() if count > 1)
    missing = sorted(tasks.keys() - counts.keys())
    unknown = sorted({r.task_id for r in results if r.task_id and r.task_id not in tasks})
    unresolved = sum(r.task_id is None for r in results)
    invalid = sum(r.error is not None for r in results)
    infra = [r for r in results if r.status == "infra_error"]
    complete = bool(results) and not (
        missing or duplicates or invalid or unresolved or unknown or infra
    )
    official = manifest is not None
    require_complete = official or strict

    def group_stats(items: list[TaskResult], catalog_count: int) -> Record:
        valid = [x for x in items if x.ticks is not None and counts[x.task_id] == 1]
        scored = valid if not require_complete or complete else []
        denom = catalog_count if require_complete else len(scored)
        blocks = len({x.block_id for x in scored})
        passed = sum(x.status == "passed" for x in valid)
        rejected = sum(x.status == "rejected" for x in valid)
        low, high = block_clustered_bootstrap_ci(scored, n_boot=n_boot, seed=seed)
        return {
            "mean_score": _points(sum(x.ticks for x in scored), denom) if scored and denom else None,
            "ci95_low": low,
            "ci95_high": high,
            "ci95_informative": blocks >= 2,
            "blocks_covered": blocks,
            "catalog_tasks": catalog_count,
            "judged": len(valid),
            "passed": passed,
            "rejected": rejected,
            "unverified": len(valid) - passed - rejected,
            "infra_errors": sum(x.status == "infra_error" for x in items),
            "pass_rate_pct": round(100 * passed / denom, 1)
            if scored and denom and passed + rejected == len(scored)
            else None,
        }

    def public_record(item: TaskResult) -> Record:
        data = asdict(item)
        if official:
            del data["trial_dir"]
        return data | {"score": item.score}

    run = None
    if manifest:
        run = {
            "run_id": manifest.run_id,
            "model_config": manifest.model_config,
            "manifest_sha256": manifest.digest,
            "environment_id": next(iter(tasks.values()))["environment_id"],
        }
    return {
        "schema_version": 2,
        "suite": "frontierchip-pd-v1.0",
        "run": run,
        "official": official and complete,
        "validation_scope": "submission_evidence_only" if official else "exploratory",
        "bootstrap": {
            "resamples": n_boot,
            "seed": seed,
            "percentile": "sorted zero-based floor(n/40), ceil(39*n/40)-1",
        },
        "overall": group_stats(results, len(tasks))
        | {"unresolved": unresolved, "invalid": invalid},
        "by_objective": {
            key: group_stats(
                [r for r in results if r.objective == key],
                sum(1 for t in tasks.values() if t["objective"] == key),
            )
            for key in OBJECTIVES
        },
        "by_pdk": {
            key: group_stats(
                [r for r in results if r.pdk == key],
                sum(1 for t in tasks.values() if t.get("pdk") == key),
            )
            for key in PDKS
        },
        "duplicate_tasks": duplicates,
        "missing_tasks": missing,
        "unknown_tasks": unknown,
        "infra_error_tasks": sorted(r.task_id for r in infra if r.task_id),
        "tasks": [
            public_record(r) for r in sorted(results, key=lambda x: (x.task_id or "", x.trial_dir))
        ],
    }


def format_report(summary: Record) -> str:
    """Show group coverage and diagnostics even when official aggregation failed."""
    ov = summary["overall"]
    label = (
        "submission evidence passed"
        if summary["official"]
        else "submission evidence failed"
        if summary["run"]
        else "exploratory"
    )
    lines = [
        f"FrontierChip PD v1.0 Score Summary ({label})",
        (
            f"  judged {ov['judged']}/{ov['catalog_tasks']}, passed {ov['passed']}, rejected {ov['rejected']}, "
            f"unverified {ov['unverified']}, infra_errors {ov['infra_errors']}, unresolved {ov['unresolved']}, invalid {ov['invalid']}"
        ),
        "  Group         Score     95% CI             Blocks   Passed / Judged   Pass rate",
    ]
    if summary["run"]:
        lines.insert(1, f"  Release {summary['release']} | Environment {summary['environment_commit']}")
        lines.insert(
            2, "  This local check does not certify release readiness or leaderboard eligibility."
        )
    for key, st in {"overall": ov, **summary["by_objective"], **summary["by_pdk"]}.items():
        if key != "overall" and not (st["judged"] or st["infra_errors"]):
            continue
        sc = f"{st['mean_score']:6.2f}" if st["mean_score"] is not None else "   n/a"
        ci = "uninformative" if st["blocks_covered"] else "n/a"
        if st["ci95_informative"]:
            ci = f"[{st['ci95_low']:5.2f}, {st['ci95_high']:5.2f}]"
        rate = f"{st['pass_rate_pct']:.1f}%" if st["pass_rate_pct"] is not None else "n/a"
        lines.append(
            f"  {key:<11}  {sc}    {ci:<17} {st['blocks_covered']:>5}    "
            f"{st['passed']:>5} / {st['judged']:<5}   {rate:>8}"
        )
    for key in ("duplicate_tasks", "unknown_tasks", "missing_tasks"):
        if summary[key] and (key != "missing_tasks" or summary["run"]):
            lines.append(f"  {key}: " + ", ".join(summary[key]))
    for row in summary["tasks"]:
        if row["error"] or row["status"] == "infra_error":
            lines.append(f"  {row['task_id'] or 'unresolved'}: {row['error'] or row['failed_gate']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Harbor jobs or trials")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX, help="Exploratory catalog")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    parser.add_argument(
        "--bootstrap", type=int, default=RESAMPLES, help="Bootstrap resamples (default 2000)"
    )
    parser.add_argument("--seed", type=int, default=SEED, help="Bootstrap seed (default 2026)")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 2 on any infra_errors, duplicates, unknown_tasks, invalid, unresolved, or missing_tasks",
    )
    parser.add_argument(
        "--official",
        type=Path,
        metavar="MANIFEST",
        help="Check submission evidence only for a complete Public-30 run",
    )
    args = parser.parse_args(argv)
    if args.bootstrap < 2:
        parser.error("--bootstrap requires at least two resamples")
    if args.official and (
        args.index.resolve() != DEFAULT_INDEX or args.bootstrap != RESAMPLES or args.seed != SEED
    ):
        parser.error("--official requires the release index, 2000 resamples and seed 2026")
    try:
        blocks, tasks, identity = load_catalog(args.index)
        manifest = Manifest.load(args.official, tasks) if args.official else None
        trials = discover_trial_dirs(args.paths)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        parser.error(f"invalid input: {error}")
    results = [parse_trial(path, blocks, tasks, manifest) for path in trials]
    summary = identity | summarize(
        results, tasks, n_boot=args.bootstrap, seed=args.seed, manifest=manifest, strict=args.strict
    )
    print(json.dumps(summary, indent=2) if args.json else format_report(summary))
    overall = summary["overall"]
    if (
        not results
        or overall["invalid"]
        or overall["unresolved"]
        or summary["duplicate_tasks"]
        or summary["unknown_tasks"]
    ):
        return 2
    if args.official and not summary["official"]:
        return 2
    if args.strict and (
        overall["infra_errors"]
        or summary["duplicate_tasks"]
        or summary["unknown_tasks"]
        or overall["invalid"]
        or overall["unresolved"]
        or summary["missing_tasks"]
    ):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
