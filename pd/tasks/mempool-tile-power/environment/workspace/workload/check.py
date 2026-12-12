"""Run the four-core MemPool public program and verify its AXI output."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASK_MODELS = {"fakeram45_256x32.sv", "fakeram45_64x64.sv"}
DIRECTIVE = re.compile(r"^\s*//\s*(?:pragma|synopsys|synthesis)\s+translate_(off|on)\b")


def synthesis_source(src: Path, dst: Path) -> None:
    """Honor synthesis-only sections, including diagnostics that refer to absent perf CSRs."""
    active = True
    contents = []
    for line in src.read_text().splitlines(keepends=True):
        directive = DIRECTIVE.match(line)
        if directive:
            resume = directive[1] == "on"
            if resume == active:
                raise ValueError(f"unbalanced translation directive in {src.name}")
            active = resume
            contents.append("\n")
        else:
            contents.append(line if active else "\n")
    if not active:
        raise ValueError(f"unterminated translation directive in {src.name}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("".join(contents))


def execute(argv: list, cwd: Path, log: Path) -> None:
    with log.open("wb") as stream:
        result = subprocess.run(argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 4096))
            raise RuntimeError(stream.read().decode(errors="replace"))


def simulate(work: Path, rtl: list[Path], top: str, tb: str, args: list[str]) -> str:
    obj = work / top
    execute(
        [
            "verilator",
            "--binary",
            "-j",
            "2",
            "--timing",
            "-Wno-fatal",
            "--top-module",
            top,
            "--Mdir",
            obj,
            "-DSYNTHESIS",
            "-DXPULPIMG=1'b0",
            "-Irtl",
            "-Irtl/register_interface/include",
            *rtl,
            ROOT / "technology/sram-models/functional/fakeram45_256x32.v",
            ROOT / "technology/sram-models/functional/fakeram45_64x64.v",
            ROOT / "workload" / tb,
        ],
        work,
        work / f"{top}.compile.log",
    )
    log = work / f"{top}.log"
    execute([obj / ("V" + top), *args], work, log)
    return log.read_text()


def check(manifest: Path = ROOT / "objective.json") -> None:
    spec = json.loads(manifest.read_bytes())
    if spec["design_id"] not in {"mf02", "mempool-tile"}:
        raise ValueError("expected a MemPool handoff")
    workload = ROOT / "workload"
    expected = json.loads((workload / "compiled/expected.json").read_bytes())
    program = workload / "compiled/tile-matmul.bin"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        sources = []
        for name in spec["inputs"]["reference_rtl"]:
            rel = Path(name)
            if rel.name in MASK_MODELS:
                continue
            synthesis_source(ROOT / rel, work / rel)
            if rel.suffix == ".sv":
                sources.append(rel)
        output = simulate(
            work, sources, "matrix_tb", "matrix_tb.sv", ["+program=" + str(program)]
        )
        lines = output.splitlines()
        if (
            f"matrix stdout {expected['stdout'].rstrip()}" not in lines
            or "four-core matrix exited 0" not in lines
        ):
            raise ValueError("four-core matrix did not produce the expected result")
        print(
            f"four-core matrix verified checksum {expected['stdout'].rstrip()}",
            flush=True,
        )
        if spec["design_id"] == "mempool-tile":
            remote_output = simulate(
                work,
                sources,
                "tb",
                "remote-tcdm.sv",
                ["+seed=1", "+period_ps=3000", "+max_cycles=10000", "+no_vcd"],
            )
            done = json.loads((work / "completion.json").read_bytes())
            if (
                done["status"] != "pass"
                or any(
                    done[k] != 32
                    for k in (
                        "north_writes",
                        "east_writes",
                        "north_reads",
                        "east_reads",
                    )
                )
                or done["units"] != 64
                or done["contended_stalls"] <= 0
            ):
                raise ValueError(
                    f"remote TCDM bank check failed: {done}\n{remote_output}"
                )
            print("remote TCDM verified 64 reads after 64 contending writes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "objective.json")
    check(parser.parse_args().manifest)
