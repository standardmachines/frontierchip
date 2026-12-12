"""Select a participant's Fmax clock and bind it in a route-local SDC."""

import argparse
import json
import os
import re
from pathlib import Path

PERIOD_ENV = "FC_PRIMARY_PERIOD_PS"


def selected_period(spec: dict, explicit: str | None) -> int:
    if spec["objective"] != "fmax":
        raise ValueError("--period-ps applies only to Fmax")
    point = spec["operating_point"]
    nominal = point.get("nominal_period_fs")
    if (
        set(point) != {"nominal_period_fs"}
        or type(nominal) is not int
        or nominal % 1000
        or not 2 <= nominal // 1000 < 2**63
    ):
        raise ValueError("invalid nominal Fmax clock period")
    period = (
        explicit
        if explicit is not None
        else os.environ.get(PERIOD_ENV, str(nominal // 1000))
    )
    if not re.fullmatch(r"[0-9]{1,19}", period) or not 1 <= int(period) < 2**63:
        raise ValueError(
            "choose a positive signed 64-bit primary period in picoseconds"
        )
    return int(period)


def bind_sdc(source: Path, work: Path, explicit: str | None) -> Path:
    spec = json.loads(Path("objective.json").read_bytes())
    if spec.get("objective") != "fmax" and explicit is None:
        return source
    period = selected_period(spec, explicit)
    roles = spec["inputs"]
    (issued,) = roles["timing_constraints"]
    if (
        roles.get("route_constraints", [issued]) != [issued]
        or Path(issued).resolve() != source.resolve()
    ):
        raise ValueError("Fmax routing requires the single issued adjustable SDC")
    # Bind the selected primary clock period into a route-local SDC copy and also bind
    # the period in ORFS subprocesses that start with a fresh environment.
    target = work / "primary.sdc"
    target.write_text(f"set ::env({PERIOD_ENV}) {period}\n" + source.read_text())
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period-ps", help="Fmax primary period in picoseconds")
    args = parser.parse_args()
    print(
        selected_period(json.loads(Path("objective.json").read_bytes()), args.period_ps)
    )
