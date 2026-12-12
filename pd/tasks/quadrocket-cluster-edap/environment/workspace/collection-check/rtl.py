"""Boot all four emitted Rocket harts and read their coherent results and the physical JTAG pins."""

import json
import re
import subprocess
import tempfile
from pathlib import Path

from check import portable_board

TAP = re.compile(r"CHIPYARD TAP checked IDCODE=00000001 DTMCS=00005071 at [1-9][0-9]*")


def verify(result: dict, transcript: str) -> None:
    expected = {
        "status": "pass",
        "unit": "coherent_handoff",
        "units": 128,
        "checked_words": 6,
    }
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError(f"incomplete QuadRocket coherent readback: {result}")
    for key in ("duration_ps", "axi_read_beats"):
        if type(result.get(key)) is not int or result[key] <= 0:
            raise ValueError(f"missing QuadRocket hardware observation: {key}")
    if sum(bool(TAP.fullmatch(line)) for line in transcript.splitlines()) != 1:
        raise ValueError("missing or ambiguous QuadRocket hardware JTAG readback")


def main() -> None:
    root = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="quadrocket-rtl-") as directory:
        work = Path(directory)
        board = work / "board.sv"
        board.write_bytes(portable_board((root / "public-check/board.sv").read_bytes()))
        model = work / "firmware.vvp"
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                model,
                "-f",
                "collection-check/rtl.f",
                board,
            ],
            cwd=root,
            check=True,
        )
        with subprocess.Popen(
            [
                "vvp",
                "-i",
                model,
                "+period_ps=2000",
                "+serial_tl_0_clock_in_period_ps=10000",
                "+jtag_TCK_period_ps=80000",
                "+max_cycles=100000",
                "+progress_cycles=5000",
                "+no_vcd",
            ],
            cwd=work,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        ) as simulation:
            assert simulation.stdout is not None
            tap_observations = []
            for line in simulation.stdout:
                print(line, end="", flush=True)
                if line.startswith("CHIPYARD TAP"):
                    tap_observations.append(line.rstrip())
            if status := simulation.wait():
                raise subprocess.CalledProcessError(status, simulation.args)
        result = json.loads((work / "completion.json").read_bytes())
        verify(result, "\n".join(tap_observations))
        print(json.dumps(result, sort_keys=True))
    print(
        "QuadRocket completed 128 coherent handoffs and verified 6 words through serial TileLink."
    )
    print("QuadRocket read JTAG IDCODE 00000001 and DTMCS 00005071.")


if __name__ == "__main__":
    main()
