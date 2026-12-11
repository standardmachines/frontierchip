"""Compile the published mapped design and verify the public traffic in a temporary directory."""

import json
import shlex
import subprocess
import tempfile
from pathlib import Path


def compiler_config(work: Path) -> Path:
    """Keep every VVP event. Pruning dead events is quadratic on this flattened netlist."""
    # Ask the compiler which installed backend will preprocess this input.
    trace = subprocess.check_output(
        ["iverilog", "-v", "-E", "-o", "/dev/null", "/dev/null"],
        stderr=subprocess.STDOUT,
        text=True,
    )
    commands = [
        line.removeprefix("preprocess: ")
        for line in trace.splitlines()
        if line.startswith("preprocess: ")
    ]
    if len(commands) != 1:
        raise RuntimeError("Icarus did not identify its active preprocessor")
    preprocessor = Path(shlex.split(commands[0])[0])
    if preprocessor.name != "ivlpp" or not preprocessor.is_file():
        raise RuntimeError(f"invalid active Icarus preprocessor: {preprocessor}")
    base = preprocessor.parent
    target = work / "ivl"
    target.mkdir()
    for original in base.iterdir():
        installed = target / original.name
        if original.name == "vvp.conf":
            config = original.read_text().splitlines()
            installed.write_text(
                "\n".join(row for row in config if row.strip() != "functor:nodangle")
                + "\n"
            )
        elif original.name in {"ivl", "ivlpp"}:
            # OSS CAD Suite locates its runtime relative to the original launcher path.
            installed.write_text(
                "#!/bin/sh\nexec " + shlex.quote(str(original)) + ' "$@"\n'
            )
            installed.chmod(0o700)
        else:
            installed.symlink_to(original)
    return target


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
    inputs = json.loads((public / "objective.json").read_bytes())["inputs"]
    bench, *models = inputs["workload"]
    with tempfile.TemporaryDirectory() as path:
        scratch = Path(path)
        subprocess.run(
            [
                "iverilog",
                "-B" + str(compiler_config(scratch)),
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
