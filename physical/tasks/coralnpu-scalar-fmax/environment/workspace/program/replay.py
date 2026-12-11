"""Run the public compiled RV32F dot and strided kernels on the Coral AXI interface."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from workload import build

HERE = Path(__file__).resolve().parent
CORE_SHA = "c742a388feaa9b60e812bb0c6a28fd743b8cbbdf23a2e2285608dd23601225af"


def compile_core(
    netlist: Path, models: list[Path], out: Path, verilator: str = "verilator"
) -> Path:
    out.mkdir(parents=True)
    with (out / "verilator.log").open("wb") as log:
        subprocess.run(
            [
                verilator,
                "--binary",
                "--timing",
                "-DSYNTHESIS",
                "-Wno-fatal",
                "-j",
                "1",
                "--top-module",
                "tb",
                "--Mdir",
                out / "build",
                HERE / "replay.sv",
                netlist,
                *models,
            ],
            cwd=out,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    return out / "build/Vtb"


def run_case(executable: Path, files: Path, beats: int) -> tuple[int, dict]:
    if (files / "completion.json").exists():
        raise FileExistsError("a fresh case directory is required")
    run = subprocess.run(
        [
            executable,
            f"+itcm_beats={beats}",
            f"+firmware={files}/itcm.hex",
            f"+initial={files}/initial.hex",
            f"+expected={files}/expected.hex",
        ],
        cwd=files,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    (files / "replay.log").write_text(run.stdout)
    if not (files / "completion.json").is_file():
        raise RuntimeError(
            f"simulation produced no completion record, see {files / 'replay.log'}"
        )
    return run.returncode, json.loads((files / "completion.json").read_bytes())


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--netlist", type=Path)
    cli.add_argument("--model", type=Path, action="append", default=[])
    cli.add_argument("--seed", default=17, type=int)
    cli.add_argument(
        "--firmware", type=Path, help="authenticated firmware from an issued package"
    )
    cli.add_argument("--verilator", default="verilator")
    cli.add_argument("--clang", default="clang")
    cli.add_argument("--linker", default="ld.lld")
    cli.add_argument("--objcopy", default="llvm-objcopy")
    args = cli.parse_args()
    core = (args.netlist or HERE / "source/CoreMiniAxi.sv").resolve()
    if (
        args.netlist is None
        and hashlib.sha256(core.read_bytes()).hexdigest() != CORE_SHA
    ):
        raise ValueError("the source core differs from its documented projection")
    with tempfile.TemporaryDirectory(prefix="coral-fp32-") as scratch:
        path = Path(scratch)
        files = path / "case"
        beats = build(
            files, args.seed, args.clang, args.linker, args.objcopy, args.firmware
        )
        exe = compile_core(
            core, [m.resolve() for m in args.model], path / "model", args.verilator
        )
        status, result = run_case(exe, files, beats)
        if status or result.get("status") != "pass":
            raise SystemExit(f"Coral replay failed: {result}")
        print(
            f"CoralNPU halted after {result['kernel_cycles']} kernel cycles and checked "
            f"{result['units']} elements and {result['bytes_checked']} memory bytes."
        )


if __name__ == "__main__":
    main()
