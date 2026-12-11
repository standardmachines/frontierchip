"""Run the public Wishbone assertions against the released neural-network reference."""

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    subprocess.run(
        [sys.executable, "workload/vectors.py", "workload/wishbone.txt", "--check"],
        cwd=ROOT,
        check=True,
    )
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "net.vvp"
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "probe",
                "-o",
                str(out),
                "-f",
                "rtl.f",
                "workload/probe.sv",
            ],
            cwd=ROOT,
            check=True,
        )
        result = subprocess.run(
            ["vvp", str(out)], cwd=ROOT, check=True, capture_output=True, text=True
        )
    if "PASS trainable_nn 44 checks" not in result.stdout.splitlines():
        raise SystemExit(f"network workload did not finish: {result.stdout}")
    print("Trainable neural network Wishbone inference and weight updates verified")


if __name__ == "__main__":
    main()
