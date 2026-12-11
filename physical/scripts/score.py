#!/usr/bin/env python3
"""Compute official FrontierChip-Physical 0-100 scores from Harbor job outputs.

Zero-dependency standard-library CLI. Reads Harbor trial directories containing
``verifier/reward.txt``, ``verifier/result.json``, and/or ``result.json``,
joins task metadata and certified physical bounds from ``physical/index.json``,
and reports overall, per-objective, and per-PDK means with block-clustered
95% bootstrap confidence intervals.

Usage:
    python3 physical/scripts/score.py <job-dir> [<job-dir> ...]
    python3 physical/scripts/score.py --json <job-dir>
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

OBJECTIVES = ("fmax", "power", "area", "edap")
PDKS = ("gf180mcuD", "sky130hd", "ihp-sg13g2", "nangate45", "asap7")
DEFAULT_INDEX = Path(__file__).resolve().parent.parent / "index.json"


@dataclass(frozen=True)
class TaskResult:
    """Normalized scoring record for one evaluated Harbor trial."""

    task_id: str
    block_id: str
    objective: str
    pdk: str
    status: str  # "passed" | "rejected" | "infra_error"
    score: float | None  # 0.0..100.0 for valid trials; None on infra_error
    failed_gate: str | None = None
    trial_dir: str = ""


def clamp(value: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, value))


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
    """Compute exact 0-100 FrontierChip-Physical bound-ratio score from metrics.

    Matches the official physical roofline formula:
      - fmax:  100 * min(1, f / fmax0)
      - power: 100 * min(1, e0 / E)
      - area:  100 * min(1, a0 / A)
      - edap:  100 * min(1, ((a0 / A) * (e0 / E) * (f / fmax0)) ** (1/3))
    """
    if objective == "fmax":
        if fmax_mhz is None or fmax0_mhz is None or fmax_mhz <= 0 or fmax0_mhz <= 0:
            raise ValueError("fmax requires positive fmax_mhz and fmax0_mhz")
        return clamp((fmax_mhz / fmax0_mhz) * 100.0, 0.0, 100.0)
    if objective == "power":
        if (
            energy_per_work_pj is None
            or e0_pj_per_work is None
            or energy_per_work_pj <= 0
            or e0_pj_per_work <= 0
        ):
            raise ValueError("power requires positive energy_per_work_pj and e0_pj_per_work")
        return clamp((e0_pj_per_work / energy_per_work_pj) * 100.0, 0.0, 100.0)
    if objective == "area":
        if area_um2 is None or a0_um2 is None or area_um2 <= 0 or a0_um2 <= 0:
            raise ValueError("area requires positive area_um2 and a0_um2")
        return clamp((a0_um2 / area_um2) * 100.0, 0.0, 100.0)
    if objective == "edap":
        vals = (area_um2, a0_um2, energy_per_work_pj, e0_pj_per_work, fmax_mhz, fmax0_mhz)
        if any(v is None or v <= 0 for v in vals):
            raise ValueError("edap requires positive area, energy, fmax, and all three bounds")
        assert area_um2 and a0_um2 and energy_per_work_pj and e0_pj_per_work and fmax_mhz and fmax0_mhz
        prod = (a0_um2 / area_um2) * (e0_pj_per_work / energy_per_work_pj) * (fmax_mhz / fmax0_mhz)
        return clamp((prod ** (1.0 / 3.0)) * 100.0, 0.0, 100.0)
    raise ValueError(f"unsupported objective: {objective!r}")


def load_catalog(index_path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load block and task lookup tables from physical/index.json."""
    doc = json.loads(index_path.read_text(encoding="utf-8"))
    blocks = {b["id"]: b for b in doc.get("blocks", ())}
    tasks = {t["task_id"]: t for t in doc.get("tasks", ())}
    return blocks, tasks


def _parse_task_id(raw: str, known_tasks: dict[str, dict[str, Any]]) -> str | None:
    cleaned = raw.strip()
    if cleaned.startswith("standardmachines/"):
        cleaned = cleaned[len("standardmachines/") :]
    if cleaned in known_tasks:
        return cleaned
    # Harbor trial directories are often named "<task_id>__<hash>" or "<task_id>_<timestamp>"
    for tid in sorted(known_tasks, key=len, reverse=True):
        if cleaned == tid or cleaned.startswith(f"{tid}__") or cleaned.startswith(f"{tid}_"):
            return tid
    return None


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _read_reward_txt(path: Path) -> float | None:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return None
        val = float(text.splitlines()[0].strip())
        if not math.isfinite(val):
            return None
        return val
    except (OSError, ValueError):
        return None


def _read_reward_json(path: Path) -> float | None:
    doc = _read_json(path)
    if doc is None:
        return None
    val = doc.get("reward")
    if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
        return float(val)
    return None


def discover_trial_dirs(roots: list[Path]) -> list[Path]:
    """Find Harbor trial directories under one or more job or trial paths."""
    found: list[Path] = []
    seen: set[Path] = set()

    def is_trial(p: Path) -> bool:
        return (
            (p / "verifier" / "reward.json").is_file()
            or (p / "verifier" / "reward.txt").is_file()
            or (p / "verifier" / "design-result.json").is_file()
            or (p / "verifier" / "result.json").is_file()
            or (
                (p / "result.json").is_file()
                and (p / "verifier").is_dir()
            )
        )

    for root in roots:
        resolved = root.resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"path not found: {root}")
        if is_trial(resolved):
            if resolved not in seen:
                seen.add(resolved)
                found.append(resolved)
            continue
        for candidate in sorted(resolved.rglob("*")):
            if candidate.is_dir() and is_trial(candidate):
                c_res = candidate.resolve()
                if c_res not in seen:
                    seen.add(c_res)
                    found.append(c_res)
    return found


def parse_trial(
    trial_dir: Path,
    blocks: dict[str, dict[str, Any]],
    tasks: dict[str, dict[str, Any]],
) -> TaskResult | None:
    """Parse one Harbor trial directory into a normalized TaskResult."""
    v_res = _read_json(trial_dir / "verifier" / "design-result.json") or _read_json(
        trial_dir / "verifier" / "result.json"
    )
    t_res = _read_json(trial_dir / "result.json")
    t_cfg = _read_json(trial_dir / "config.json")

    candidates: list[str] = []
    if v_res and isinstance(v_res.get("task_id"), str):
        candidates.append(v_res["task_id"])
    if t_res:
        for key in ("task_name", "task_id"):
            if isinstance(t_res.get(key), str):
                candidates.append(t_res[key])
    if t_cfg:
        task_node = t_cfg.get("task")
        if isinstance(task_node, dict) and isinstance(task_node.get("path"), str):
            candidates.append(Path(task_node["path"]).name)
        if isinstance(t_cfg.get("task_name"), str):
            candidates.append(t_cfg["task_name"])
    candidates.append(trial_dir.name)

    task_id = None
    for cand in candidates:
        task_id = _parse_task_id(cand, tasks)
        if task_id is not None:
            break
    if task_id is None:
        return None

    task_meta = tasks[task_id]
    block_id = task_meta["block_id"]
    objective = task_meta["objective"]
    pdk = blocks[block_id]["pdk"]

    reward_val = _read_reward_json(trial_dir / "verifier" / "reward.json")
    if reward_val is None:
        reward_val = _read_reward_txt(trial_dir / "verifier" / "reward.txt")
    if reward_val is None and t_res:
        vr = t_res.get("verifier_result")
        if isinstance(vr, dict):
            rewards = vr.get("rewards")
            if isinstance(rewards, dict) and isinstance(rewards.get("reward"), (int, float)):
                reward_val = float(rewards["reward"])

    failed_gate: str | None = None
    classification: str | None = None
    if v_res:
        raw_cls = v_res.get("classification")
        if isinstance(raw_cls, str):
            classification = raw_cls
        gates = v_res.get("gates")
        if isinstance(gates, list):
            for gate in gates:
                if isinstance(gate, dict) and gate.get("passed") is False:
                    failed_gate = str(gate.get("reason") or gate.get("name") or "rejected")
                    break
        if failed_gate is None and isinstance(v_res.get("terminal_outcome"), str):
            out_s = v_res["terminal_outcome"]
            if out_s not in ("passed", "accepted"):
                failed_gate = out_s

    if classification in ("infrastructure_error", "verifier_fault", "internal_error"):
        return TaskResult(
            task_id=task_id,
            block_id=block_id,
            objective=objective,
            pdk=pdk,
            status="infra_error",
            score=None,
            failed_gate=failed_gate or classification,
            trial_dir=str(trial_dir),
        )

    if reward_val is None:
        if v_res and classification in ("candidate_rejected", "budget_exhausted_candidate"):
            return TaskResult(
                task_id=task_id,
                block_id=block_id,
                objective=objective,
                pdk=pdk,
                status="rejected",
                score=0.0,
                failed_gate=failed_gate or classification,
                trial_dir=str(trial_dir),
            )
        return TaskResult(
            task_id=task_id,
            block_id=block_id,
            objective=objective,
            pdk=pdk,
            status="infra_error",
            score=None,
            failed_gate="missing_reward",
            trial_dir=str(trial_dir),
        )

    # Harbor rewards are in [0, 1] (verifier writes reward_numerator / 1000).
    score_100 = clamp(reward_val * 100.0, 0.0, 100.0)
    status = "passed" if score_100 > 0.0 else "rejected"
    return TaskResult(
        task_id=task_id,
        block_id=block_id,
        objective=objective,
        pdk=pdk,
        status=status,
        score=round(score_100, 4),
        failed_gate=None if status == "passed" else (failed_gate or "rejected"),
        trial_dir=str(trial_dir),
    )


def block_clustered_bootstrap_ci(
    results: list[TaskResult],
    *,
    n_boot: int = 2000,
    seed: int = 2026,
    alpha: float = 0.05,
) -> tuple[float | None, float | None]:
    """Compute a 95% block-clustered bootstrap CI over scored trials.

    Resamples blocks with replacement so the four correlated objectives on each
    hardware block remain clustered together.
    """
    by_block: dict[str, list[float]] = defaultdict(list)
    for r in results:
        if r.score is not None:
            by_block[r.block_id].append(r.score)
    block_ids = sorted(by_block)
    n_blocks = len(block_ids)
    if n_blocks == 0:
        return None, None
    if n_blocks == 1:
        vals = by_block[block_ids[0]]
        m = sum(vals) / len(vals)
        return round(m, 2), round(m, 2)

    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_boot):
        total = 0.0
        count = 0
        for _ in range(n_blocks):
            vals = by_block[block_ids[rng.randrange(n_blocks)]]
            total += sum(vals)
            count += len(vals)
        means.append(total / count)
    means.sort()
    lo_idx = max(0, int(math.floor((alpha / 2.0) * n_boot)))
    hi_idx = min(n_boot - 1, int(math.ceil((1.0 - alpha / 2.0) * n_boot)) - 1)
    return round(means[lo_idx], 2), round(means[hi_idx], 2)


def summarize(
    results: list[TaskResult],
    *,
    n_boot: int = 2000,
    seed: int = 2026,
    total_catalog_tasks: int = 120,
) -> dict[str, Any]:
    """Aggregate overall, per-objective, and per-PDK score summaries."""
    valid = [r for r in results if r.score is not None]
    infra = [r for r in results if r.status == "infra_error"]
    passed = [r for r in valid if r.status == "passed"]

    def group_stats(items: list[TaskResult]) -> dict[str, Any]:
        scored = [x for x in items if x.score is not None]
        n_pass = sum(1 for x in scored if x.status == "passed")
        n_infra = sum(1 for x in items if x.status == "infra_error")
        mean_val = round(sum(x.score for x in scored) / len(scored), 2) if scored else None
        ci_lo, ci_hi = block_clustered_bootstrap_ci(scored, n_boot=n_boot, seed=seed)
        return {
            "mean_score": mean_val,
            "ci95_low": ci_lo,
            "ci95_high": ci_hi,
            "judged": len(scored),
            "passed": n_pass,
            "rejected": len(scored) - n_pass,
            "infra_errors": n_infra,
            "pass_rate_pct": round(100.0 * n_pass / len(scored), 1) if scored else None,
        }

    by_objective = {
        obj: group_stats([r for r in results if r.objective == obj]) for obj in OBJECTIVES
    }
    by_pdk = {pdk: group_stats([r for r in results if r.pdk == pdk]) for pdk in PDKS}

    overall = group_stats(results)
    overall["catalog_tasks"] = total_catalog_tasks
    overall["blocks_covered"] = len({r.block_id for r in valid})

    return {
        "schema_version": 1,
        "suite": "frontierchip-physical-v1.0",
        "overall": overall,
        "by_objective": by_objective,
        "by_pdk": by_pdk,
        "infra_error_tasks": [r.task_id for r in infra],
        "tasks": [asdict(r) for r in sorted(results, key=lambda x: x.task_id)],
    }


def format_report(summary: dict[str, Any]) -> str:
    """Render a compact terminal table for human inspection."""
    ov = summary["overall"]
    lines: list[str] = []
    score_str = f"{ov['mean_score']:.2f}" if ov["mean_score"] is not None else "n/a"
    ci_str = (
        f"[{ov['ci95_low']:.2f}, {ov['ci95_high']:.2f}]"
        if ov["ci95_low"] is not None
        else "[n/a]"
    )
    pass_str = f"{ov['pass_rate_pct']:.1f}%" if ov["pass_rate_pct"] is not None else "n/a"
    lines.append("FrontierChip-Physical v1.0 Score Summary")
    lines.append(
        f"  Overall: {score_str} / 100  95% block-clustered CI {ci_str}  "
        f"(judged {ov['judged']}/{ov['catalog_tasks']}, passed {ov['passed']} [{pass_str}], "
        f"rejected {ov['rejected']}, infra_errors {ov['infra_errors']})"
    )
    lines.append("")
    lines.append("  Objective   Score    95% CI             Passed / Judged")
    lines.append("  ---------   ------   ----------------   ---------------")
    for obj in OBJECTIVES:
        st = summary["by_objective"][obj]
        sc = f"{st['mean_score']:6.2f}" if st["mean_score"] is not None else "   n/a"
        ci = (
            f"[{st['ci95_low']:5.2f}, {st['ci95_high']:5.2f}]"
            if st["ci95_low"] is not None
            else "     [n/a]      "
        )
        lines.append(f"  {obj:<9s}   {sc}   {ci:<16s}   {st['passed']:>3d} / {st['judged']:<3d}")
    lines.append("")
    lines.append("  PDK          Score    Passed / Judged")
    lines.append("  ----------   ------   ---------------")
    for pdk in PDKS:
        st = summary["by_pdk"][pdk]
        if st["judged"] == 0 and st["infra_errors"] == 0:
            continue
        sc = f"{st['mean_score']:6.2f}" if st["mean_score"] is not None else "   n/a"
        lines.append(f"  {pdk:<10s}   {sc}   {st['passed']:>3d} / {st['judged']:<3d}")
    if summary["infra_error_tasks"]:
        lines.append("")
        lines.append(
            f"  WARNING: {len(summary['infra_error_tasks'])} task(s) had infrastructure errors: "
            + ", ".join(summary["infra_error_tasks"][:10])
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute official FrontierChip-Physical 0-100 scores from Harbor job outputs."
    )
    parser.add_argument("paths", nargs="+", type=Path, help="Harbor job or trial directory(ies)")
    parser.add_argument(
        "--index",
        type=Path,
        default=DEFAULT_INDEX,
        help="Path to physical/index.json (default: sibling ../index.json)",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument(
        "--bootstrap", type=int, default=2000, help="Bootstrap resamples for 95%% CI (default: 2000)"
    )
    parser.add_argument("--seed", type=int, default=2026, help="PRNG seed for bootstrap CI")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if any infrastructure errors are detected",
    )
    args = parser.parse_args(argv)

    blocks, tasks = load_catalog(args.index)
    trial_dirs = discover_trial_dirs(args.paths)

    # Deduplicate by task_id keeping the latest discovered trial directory if repeated.
    by_task: dict[str, TaskResult] = {}
    for tdir in trial_dirs:
        parsed = parse_trial(tdir, blocks, tasks)
        if parsed is not None:
            by_task[parsed.task_id] = parsed

    summary = summarize(
        list(by_task.values()),
        n_boot=args.bootstrap,
        seed=args.seed,
        total_catalog_tasks=len(tasks),
    )

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(format_report(summary))

    if args.strict and summary["overall"]["infra_errors"] > 0:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
