"""Boot the public FP64 firmware on the Microwatt RTL and the issued SKY130 netlist."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARD_PASS = (
    "PASS Microwatt booted, multiplied the GPIO operand, and verified SRAM readback"
)


def source_files() -> tuple[list[Path], list[Path]]:
    """Select the public RTL and behavioral hard blocks from the original source lock."""
    files = json.loads((ROOT / "provenance/inputs.json").read_bytes())["files"]
    by_role: dict[str, list[Path]] = {"rtl": [], "hard-model": []}
    for record in files:
        if record["role"] in by_role:
            by_role[record["role"]].append(
                ROOT / "reference" / record["repository"] / record["path"]
            )
    return by_role["rtl"], by_role["hard-model"]


def replay(design: str, sources: list[Path], image: bytes) -> None:
    """Compile this implementation, boot over SPI and require the GPIO board's verdict."""
    print(f"Booting {design} Microwatt", flush=True)
    with tempfile.TemporaryDirectory(prefix=f"microwatt-{design}-") as directory:
        work = Path(directory)
        (work / "program.hex").write_bytes(image)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-grelative-include",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-I",
                ROOT / "reference/orfs/flow/designs/src/microwatt",
                "-s",
                "public_microwatt_service",
                "-o",
                "service.vvp",
                ROOT / "workload/service.sv",
                *sources,
            ],
            cwd=work,
            check=True,
        )
        result = subprocess.run(
            ["vvp", "service.vvp", "+operand=257", f"+bytes={len(image.splitlines())}"],
            cwd=work,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        if result.returncode or result.stdout.splitlines().count(BOARD_PASS) != 1:
            raise SystemExit(
                f"{design} FP64 firmware failed ({result.returncode})\n" + result.stdout
            )
        print(
            f"{design} FP64 firmware reported the expected GPIO signature", flush=True
        )


def main() -> None:
    image = (ROOT / "simulation/fp64.hex").read_bytes()
    if (
        not re.fullmatch(rb"(?:[0-9a-f]{2}\n){4,4096}", image)
        or len(image.splitlines()) % 4
    ):
        raise ValueError("expected a word-aligned SPI image with one hex byte per line")
    rtl, hard = source_files()
    cells = sorted((ROOT / "simulation/sky130_fd_sc_hd/cells").glob("*/*_[0-9]*.v"))
    replay("reference", [*rtl, *hard], image)
    replay("mapped", [ROOT / "mapped/microwatt.v", *cells, *hard], image)
    print(
        "PASS Microwatt reference and mapped processors each verified "
        "two rounded binary64 products."
    )


if __name__ == "__main__":
    main()
