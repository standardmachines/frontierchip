"""Run the participant's design-specific gate or RTL diagnostic from a frozen public kit."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    spec = json.loads((root / "workload/sources.json").read_bytes())
    check = json.loads((root / "workload/check.json").read_bytes())
    sources = [
        root / path for role in check["source_roles"] for path in spec["inputs"][role]
    ]
    bench = root / check["testbench"]
    period_ps = check["period_ps"]
    with tempfile.TemporaryDirectory(prefix=f"{spec['design_id']}-check-") as directory:
        work = Path(directory)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                "run.vvp",
                *["-D" + name for name in check["defines"]],
                *sources,
                bench,
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(
            ["vvp", "run.vvp", f"+period_ps={period_ps}"], cwd=work, check=True
        )
        result = json.loads((work / "completion.json").read_bytes())
        for key, value in check["expected"].items():
            if type(result.get(key)) is not type(value) or result[key] != value:
                raise ValueError(f"diagnostic field {key} failed")
        first = last = None
        with (work / "activity.vcd").open("rb") as vcd:
            for line in vcd:
                if line.startswith(b"#"):
                    last = int(line[1:])
                    if first is None:
                        first = last
        if (
            first is None
            or last is None
            or last <= first
            or last - first != result["duration_ps"]
        ):
            raise ValueError("activity window differs from checked completion")
        if result["duration_ps"] % period_ps:
            raise ValueError("work did not end on a whole clock interval")
    print(check["success_line"])


if __name__ == "__main__":
    main()
