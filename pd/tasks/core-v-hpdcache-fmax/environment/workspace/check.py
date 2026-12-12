"""Compile the published mapped design and verify the public traffic in a temporary directory."""

import json
import subprocess
import tempfile
from pathlib import Path


def check_completion(expected: dict, observed: dict) -> None:
    """Report the measured public counters only after verifying every expected value."""
    if observed.get("status") != "pass" or any(
        type(observed.get(key)) is not type(value) or observed.get(key) != value
        for key, value in expected.items()
    ):
        raise ValueError("mapped public workload did not meet its completion contract")
    if type(observed.get("duration_ps")) is not int or observed["duration_ps"] <= 0:
        raise ValueError("mapped public workload did not report a positive duration")


def completion_line(name: str, counters: dict) -> str:
    values = " ".join(f"{key}={counters[key]}" for key in sorted(counters))
    return f"PASS {name.upper()} {values}"


def main() -> None:
    public = Path(__file__).resolve().parent
    config = json.loads((public / "public-workload.json").read_bytes())
    inputs = json.loads((public / "workload/sources.json").read_bytes())["inputs"]
    bench, *models = inputs["workload"]
    with tempfile.TemporaryDirectory() as path:
        scratch = Path(path)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                "traffic.vvp",
                *(
                    public / item
                    for item in [*models, *inputs["mapped_netlist"], bench]
                ),
            ],
            cwd=scratch,
            check=True,
        )
        subprocess.run(
            [
                "vvp",
                "traffic.vvp",
                "+no_vcd",
                "+period_ps=10000",
                "+seed=21",
                f"+max_cycles={config['cycles']}",
            ],
            cwd=scratch,
            check=True,
        )
        observed = json.loads((scratch / "completion.json").read_bytes())
        expected = config["completion"]
        check_completion(expected, observed)
        print(
            completion_line(config["design"], {key: observed[key] for key in expected})
        )


if __name__ == "__main__":
    main()
