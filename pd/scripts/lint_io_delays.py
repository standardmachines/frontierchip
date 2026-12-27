#!/usr/bin/env python3
"""Check that Fmax and EDAP I/O delays scale with the submitted clock period.

The agent chooses the period of these tasks. A fixed I/O delay on a clock that
follows FC_PRIMARY_PERIOD_PS uses up the period as it shrinks, so it caps the
reachable frequency whatever the layout does.

Each active SDC is evaluated by sdc_probe.tcl at the nominal period and at twice
the nominal period. Every delay is then `share * period + fixed`. On a clock that
scales, a finding is raised when:

1. the delay does not move with the period at all (share 0, fixed not 0), or
2. a max delay has a positive fixed part, which still floors the period.

Delays on clocks with a fixed period may stay fixed. Generated clocks count as
scaling. When both Fmax and EDAP tasks are present for a block, their SDCs must
be identical; EDAP-only releases (v1.5+) validate each EDAP SDC directly. Prompts
must state the share of each max delay, as `20%`, `0.20x` or `0.2 * period`.

Requires tclsh 8.5 or later.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PROBE = Path(__file__).resolve().with_name("sdc_probe.tcl")
OBJECTIVES = ("fmax", "edap")
RELEASE_VARIABLE_OBJECTIVES: dict[str, tuple[str, ...]] = {
    "1.0": ("fmax", "edap"),
    "1.1": ("fmax", "edap"),
    "1.2": ("fmax", "edap"),
    "1.5": ("edap",),
}
TOLERANCE = 1e-6

# Reviewed exceptions, as (kind, clock, bound, fixed value in SDC units).
# basilisk-digital: 0.55 ns is the HyperBus chip-select skew allowance. It loosens the
# hold check and takes nothing from the period.
ALLOWED_FIXED: dict[str, frozenset[tuple[str, str, str, float]]] = {
    "basilisk-digital": frozenset({("output", "clk_sys", "min", 0.55)}),
}
# Prompts that describe the scaling in words because delays combine several terms.
SHARES_IN_WORDS = frozenset({"basilisk-digital", "riscboy-180"})


@dataclass(frozen=True)
class Delay:
    """One I/O delay as a function of the primary period."""

    kind: str
    clock: str
    bound: str
    share: float
    fixed: float
    scaling_clock: bool

    def __str__(self) -> str:
        return (
            f"set_{self.kind}_delay -{self.bound} on {self.clock}: "
            f"{self.share:.4%} of the period + {self.fixed:g} fixed"
        )


def probe(sdc: Path, period_ps: int) -> tuple[dict[str, float], list[tuple[str, str, str, float]]]:
    """Return literal clock periods and ordered I/O delays at one primary period."""
    tclsh = shutil.which("tclsh")
    if tclsh is None:
        raise RuntimeError("tclsh is required to evaluate SDC files")
    result = subprocess.run(
        [tclsh, str(PROBE), str(sdc)],
        env=os.environ | {"FC_PRIMARY_PERIOD_PS": str(period_ps)},
        capture_output=True,
        text=True,
    )
    if result.returncode:
        reason = (result.stderr.strip().splitlines() or ["no error text"])[0]
        raise ValueError(f"SDC did not evaluate: {reason}")
    clocks: dict[str, float] = {}
    delays: list[tuple[str, str, str, float]] = []
    for line in result.stdout.splitlines():
        kind, *fields = line.split("\t")
        if kind == "clock":
            clocks[fields[0]] = float(fields[1])
        elif kind == "delay":
            delays.append((fields[0], fields[1], fields[2], float(fields[3])))
    return clocks, delays


def analyze(sdc: Path, nominal_ps: int) -> list[Delay]:
    """Split every I/O delay into its period share and its fixed part."""
    clocks, nominal = probe(sdc, nominal_ps)
    doubled_clocks, doubled = probe(sdc, 2 * nominal_ps)
    if [d[:3] for d in nominal] != [d[:3] for d in doubled]:
        raise ValueError("SDC issues different I/O delays at different periods")
    moving = {name for name, period in clocks.items() if doubled_clocks[name] != period}
    if not moving:
        raise ValueError("no clock follows FC_PRIMARY_PERIOD_PS")
    # Clocks may scale by a multiple, so measure shares against the primary period itself.
    unit = min(clocks[name] for name in moving)
    delays = []
    for (kind, clock, bound, low), (*_, high) in zip(nominal, doubled, strict=True):
        share = (high - low) / unit
        delays.append(
            Delay(
                kind,
                clock,
                bound,
                share,
                low - share * unit,
                clock in moving or clock not in clocks,
            )
        )
    return delays


def fixed_delays(block: str, delays: list[Delay]) -> list[Delay]:
    """Return delays that hold back a scaling clock, apart from reviewed exceptions."""
    allowed = ALLOWED_FIXED.get(block, frozenset())
    found = []
    for delay in delays:
        if not delay.scaling_clock or abs(delay.fixed) <= TOLERANCE:
            continue
        constant = abs(delay.share) <= TOLERANCE
        if not constant and not (delay.bound == "max" and delay.fixed > 0):
            continue
        if constant and (delay.kind, delay.clock, delay.bound, round(delay.fixed, 6)) in allowed:
            continue
        found.append(delay)
    return list(dict.fromkeys(found))


def missing_shares(instruction: str, delays: list[Delay]) -> list[float]:
    """Return max-delay percentages on scaling clocks that the prompt does not state."""
    stated = [float(v) for v in re.findall(r"(\d+(?:\.\d+)?)%", instruction)]
    stated += [100 * float(v) for v in re.findall(r"\b(\d+\.\d+)(?:x\b| \* )", instruction)]
    shares = {
        round(100 * d.share, 4)
        for d in delays
        if d.scaling_clock and d.bound == "max" and abs(d.share) > TOLERANCE
    }
    return sorted(s for s in shares if not any(abs(s - v) <= 0.005 + TOLERANCE for v in stated))


def _expected_variable_objectives(pd_dir: Path, index: dict) -> tuple[str, ...] | None:
    release_path = pd_dir / "RELEASE"
    release = (
        release_path.read_text(encoding="utf-8").strip()
        if release_path.is_file()
        else index.get("release")
    )
    if release is None:
        return None
    if not isinstance(release, str):
        raise ValueError(f"unsupported or invalid release version: {release!r}")
    match = re.fullmatch(r"([0-9]+\.[0-9]+)\.[0-9]+(?:-regraded)?", release.strip())
    if not match or match.group(1) not in RELEASE_VARIABLE_OBJECTIVES:
        raise ValueError(f"unsupported or invalid release version: {release!r}")
    return RELEASE_VARIABLE_OBJECTIVES[match.group(1)]


def lint(pd_dir: Path) -> list[str]:
    """Check every variable-period (Fmax/EDAP) task under a pd directory."""
    index = json.loads((pd_dir / "index.json").read_text(encoding="utf-8"))
    findings: list[str] = []
    try:
        expected_goals = _expected_variable_objectives(pd_dir, index)
    except ValueError as exc:
        return [str(exc)]
    active: dict[str, dict[str, bytes]] = {}
    for row in sorted(index["tasks"], key=lambda r: r["task_id"]):
        if row["objective"] not in OBJECTIVES:
            continue
        task, block = row["task_id"], row["block_id"]
        workspace = pd_dir / "tasks" / task / "environment/workspace"
        objective = json.loads((workspace / "objective.json").read_text(encoding="utf-8"))
        (rel,) = objective["inputs"]["timing_constraints"]
        sdc = workspace / rel
        if not sdc.is_file():
            findings.append(f"{task}: active SDC {rel} is not in the checkout")
            continue
        active.setdefault(block, {})[row["objective"]] = sdc.read_bytes()
        nominal_ps, rest = divmod(objective["operating_point"]["nominal_period_fs"], 1000)
        if rest:
            findings.append(f"{task}: nominal period is not a whole number of picoseconds")
            continue
        try:
            delays = analyze(sdc, nominal_ps)
        except ValueError as exc:
            findings.append(f"{task}: {exc}")
            continue
        findings += [f"{task}: fixed I/O delay, {d}" for d in fixed_delays(block, delays)]
        if block not in SHARES_IN_WORDS:
            instruction = (pd_dir / "tasks" / task / "instruction.md").read_text(encoding="utf-8")
            findings += [
                f"{task}: instruction.md does not state the {s:g}% max I/O delay share"
                for s in missing_shares(instruction, delays)
            ]
    if not active:
        findings.append("index.json contains no Fmax or EDAP tasks")
    for block, sdcs in sorted(active.items()):
        if expected_goals is not None and set(sdcs) != set(expected_goals):
            findings.append(
                f"{block}: expected variable-period objectives {sorted(expected_goals)}, "
                f"found {sorted(sdcs)}"
            )
        if len(sdcs) == 2 and sdcs["fmax"] != sdcs["edap"]:
            findings.append(f"{block}: Fmax and EDAP use different SDCs")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pd-dir", type=Path, default=Path(__file__).resolve().parents[1])
    findings = lint(parser.parse_args(argv).pd_dir)
    for finding in findings:
        print(f"FAIL: {finding}", file=sys.stderr)
    if findings:
        print(f"FAIL: {len(findings)} I/O delay finding(s)", file=sys.stderr)
        return 1
    print("OK: every variable-period (Fmax/EDAP) I/O delay on a scaling clock follows the submitted period")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
