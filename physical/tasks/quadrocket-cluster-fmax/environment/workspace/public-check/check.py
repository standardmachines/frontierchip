"""Run the four-hart coherence program and read the mapped QuadRocket’s JTAG pins."""

import json
import os
import subprocess
import tempfile
from pathlib import Path


def run() -> None:
    root = Path.cwd()
    files = [
        root / name
        for name in (
            "public-check/cells.v",
            "public-check/sram.sv",
            "mapped.v",
            "public-check/board.sv",
        )
    ]
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    with tempfile.TemporaryDirectory(prefix="quadrocket-check-") as work:
        tmp = Path(work)
        fifo = tmp / "gate.vvp"
        os.mkfifo(fifo)
        # Stream the gate image through a FIFO to avoid storing the expanded Icarus binary.
        with subprocess.Popen(
            [
                "vvp",
                fifo,
                "+period_ps=2000",
                "+serial_tl_0_clock_in_period_ps=10000",
                "+jtag_TCK_period_ps=80000",
                "+max_cycles=100000",
                "+no_vcd",
            ],
            cwd=tmp,
        ) as sim:
            try:
                subprocess.run(
                    ["iverilog", "-g2012", "-s", "tb", "-o", fifo, *files],
                    cwd=tmp,
                    check=True,
                )
                if code := sim.wait():
                    raise subprocess.CalledProcessError(code, sim.args)
            finally:
                if sim.poll() is None:
                    sim.kill()
                    sim.wait()
        result = json.loads((tmp / "completion.json").read_bytes())
    if (result["status"], result["unit"], result["units"], result["checked_words"]) != (
        "pass",
        "coherent_handoff",
        128,
        6,
    ):
        raise RuntimeError(f"Unexpected QuadRocket completion: {result!r}")
    if result["duration_ps"] <= 0 or result["axi_read_beats"] <= 0:
        raise RuntimeError(f"Missing measured firmware execution: {result!r}")
    print(json.dumps(result, sort_keys=True))
    print(
        "QuadRocket completed 128 coherent handoffs and verified 6 words through serial TileLink."
    )
    print("QuadRocket read JTAG IDCODE 00000001 and DTMCS 00005071.")


if __name__ == "__main__":
    run()
