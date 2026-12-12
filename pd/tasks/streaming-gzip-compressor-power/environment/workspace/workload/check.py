"""Decode the actual gzip member bytes emitted by the published reference implementation."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    sys.dont_write_bytecode = True
    from gzip_oracle import SEED, SIZES, certify, payloads

    root = Path(__file__).resolve().parents[1]
    spec = json.loads((root / "objective.json").read_bytes())
    inputs = [root / name for name in spec["inputs"]["reference_rtl"]]
    with tempfile.TemporaryDirectory(prefix="bc13-check-") as directory:
        work = Path(directory)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                "run.vvp",
                *inputs,
                root / "workload/members/capture.sv",
            ],
            cwd=work,
            check=True,
        )
        subprocess.run(["vvp", "run.vvp", "+period_ps=20000"], cwd=work, check=True)
        result = json.loads((work / "completion.json").read_bytes())
        if result != {
            "status": "pass",
            "reason": "",
            "units": 5377,
            "members": 3,
            "encoded_bytes": 5000,
            "duration_ps": 239370000,
        }:
            raise ValueError(f"gzip workload did not complete: {result}")
        captured = (work / "members.hex").read_text()
        if not captured.endswith("-\n"):
            raise ValueError("missing final gzip member boundary")
        streams = [bytes.fromhex(member) for member in captured[:-2].split("-\n")]
        certify(streams, payloads(SEED, SIZES))
        timestamps = (
            int(line[1:])
            for line in (work / "activity.vcd").read_bytes().splitlines()
            if line.startswith(b"#")
        )
        first = next(timestamps)
        last = max(timestamps, default=first)
        if last - first != result["duration_ps"]:
            raise ValueError("active waveform differs from checked completion")
    print(
        "BC13 PASS 5377 round-tripped input bytes, 3 gzip members and 5000 checked encoded bytes."
    )


if __name__ == "__main__":
    main()
