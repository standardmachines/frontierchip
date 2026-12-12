"""Replay the same AXI scoreboards on the generated mesh and the issued gate netlist."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = "mesh_distributions"
SEED = 17
PATTERNS = {"uniform": (16, 768), "transpose": (12, 24), "hotspot": (15, 30)}
PACKAGES = [
    "reference/common_cells/src/cc_pkg.sv",
    "reference/axi/src/axi_pkg.sv",
    "reference/FlooNoC/hw/floo_pkg.sv",
    "reference/generated/floo_axi_mesh_noc_pkg.sv",
]
REFERENCE = [
    "+libext+.sv",
    "-y",
    "reference/FlooNoC/hw",
    "-y",
    "reference/axi/src",
    "-y",
    "reference/common_cells/src",
    "-y",
    "reference/tech_cells_generic/src/rtl",
    "reference/generated/floo_axi_mesh_noc.sv",
]
MAPPED = ["technology/cells.v", "mapped/mesh.v"]


def replay(design: str, sources: list[str]) -> None:
    """Compile one DUT in isolation and verify each scoreboard's completion counts."""
    print(f"Building {design} mesh", flush=True)
    with tempfile.TemporaryDirectory(prefix=f"floo-{design}-") as directory:
        work = Path(directory)
        objects = work / "obj"
        with (work / "build.log").open("w+b") as log:
            build = subprocess.run(
                [
                    "verilator",
                    "--binary",
                    "--timing",
                    "-j",
                    "1",
                    "-Wno-fatal",
                    "-DSYNTHESIS",
                    "-Ireference/FlooNoC/hw/include",
                    "-Ireference/axi/include",
                    "-Ireference/common_cells/include",
                    "--Mdir",
                    objects,
                    "--top-module",
                    BENCH,
                    *PACKAGES,
                    *sources,
                    "workload/traffic.sv",
                    "workload/distributions.sv",
                ],
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            if build.returncode:
                log.seek(max(0, log.tell() - 64 * 1024))
                raise SystemExit(
                    f"{design} build failed ({build.returncode})\n"
                    + log.read().decode(errors="replace")
                )

        for pattern, (managers, count) in PATTERNS.items():
            result = subprocess.run(
                [objects / f"V{BENCH}", f"+pattern={pattern}", f"+seed={SEED}"],
                cwd=work,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            prefix = (
                f"PASS {pattern} {managers} managers {count} AXI writes "
                f"{count} ordered AXI reads, seed={SEED} cycles="
            )
            lines = [s for s in result.stdout.splitlines() if s.startswith("PASS ")]
            if (
                result.returncode
                or len(lines) != 1
                or not re.fullmatch(re.escape(prefix) + r"[1-9][0-9]*", lines[0])
            ):
                raise SystemExit(
                    f"{design} {pattern} replay failed ({result.returncode})\n"
                    + result.stdout
                )
            print(f"{design} {lines[0]}", flush=True)


if __name__ == "__main__":
    replay("reference", REFERENCE)
    replay("mapped", MAPPED)
    total = sum(count for _, count in PATTERNS.values())
    print(
        f"PASS FlooNoC reference and mapped mesh each completed {total} AXI writes "
        f"and {total} ordered AXI reads."
    )
