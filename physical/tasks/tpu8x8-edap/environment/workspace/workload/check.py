"""Replay the public signed matrices on the mapped TPU and IHP simulation cells."""

import json
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    """Require the expected element count and complete measured activity window."""
    root = Path.cwd()
    bench = Path(__file__).with_name("tb.sv").resolve()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                "matrices.vvp",
                root / "simulation_cells.v",
                root / "mapped.v",
                bench,
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(
            ["vvp", "matrices.vvp", "+period_ps=40000", "+seed=17", "+max_cycles=1000"],
            cwd=work,
            check=True,
        )
        expected = {
            "status": "pass",
            "unit": "matrix_element",
            "units": 384,
            "duration_ps": 3920000,
            "result_banks": 3,
        }
        if json.loads((work / "completion.json").read_bytes()) != expected:
            raise ValueError("incomplete public TPU matrix product")
        print(
            "PASS TPU8x8 384 signed matrix elements across 6 output SRAMs in 3920000 ps"
        )


if __name__ == "__main__":
    main()
