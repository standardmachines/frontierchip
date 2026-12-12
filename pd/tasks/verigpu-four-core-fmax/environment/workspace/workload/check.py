"""Run the visible host-copy and four-core arithmetic test on the frozen gate-level map."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    liberty = root / "technology/NangateOpenCellLibrary_typical.lib"
    netlist = root / "mapped/netlist.v"
    with tempfile.TemporaryDirectory(prefix="verigpu-") as scratch:
        work = Path(scratch)
        for source, target in (
            (liberty, "nangate.lib"),
            (netlist, "netlist.v"),
            (root / "technology/small_mem.sv", "small_mem.sv"),
        ):
            (work / target).symlink_to(source.resolve(strict=True))
        for name in ("probe.sv", "kernel.hex"):
            shutil.copyfile(root / "workload" / name, work / name)
        subprocess.run(
            [
                "yosys",
                "-Q",
                "-T",
                "-q",
                "-p",
                "read_liberty -ignore_miss_func -ignore_miss_dir "
                "-ignore_miss_data_latch nangate.lib; "
                "write_verilog -noattr -norename cells.v",
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "copy_and_kernel",
                "-o",
                "check.vvp",
                "probe.sv",
                "small_mem.sv",
                "cells.v",
                "netlist.v",
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(
            ["vvp", "check.vvp"],
            cwd=work,
            check=True,
            env={**os.environ, "LC_ALL": "C"},
        )


if __name__ == "__main__":
    main()
