"""Run the public SIMT program on a mapped Vortex and compare it with the CPU oracle."""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import tempfile
from pathlib import Path

from oracle import SUCCESS, THREADS, render

HERE = Path(__file__).resolve().parent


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


def replay(kit: Path, program: Path) -> None:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "tb.sv").write_text(
            render(program.read_bytes(), 25, HERE / "bench.sv.in")
        )
        subprocess.run(
            [
                "iverilog",
                "-B" + str(compiler_config(work)),
                "-g2012",
                "-s",
                "tb",
                "-o",
                "gpu.vvp",
                "tb.sv",
                kit / "mapped.v",
                kit / "cells.v",
                HERE / "fakeram45_models.sv",
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(
            ["vvp", "gpu.vvp", "+no_trace", "+period_ps=5001"], cwd=work, check=True
        )
        completed = json.loads((work / "completion.json").read_text())
        if completed.get("status") != "pass" or any(
            completed.get(field) != THREADS
            for field in ("units", "sums", "gathers", "reductions", "identities")
        ):
            raise ValueError("the complete four-warp GPU workload did not retire")
    print(SUCCESS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=Path.cwd())
    parser.add_argument("--program", type=Path, default=HERE / "kernel.bin")
    args = parser.parse_args()
    replay(args.kit.resolve(), args.program.resolve())
