"""Compile and replay the participant's examples using Icarus Verilog."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def logged(command: list, cwd: Path) -> None:
    """Keep large successful simulator logs out of the participant's terminal."""
    with tempfile.TemporaryFile() as log:
        result = subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            log.seek(max(0, log.tell() - 4096))
            sys.stderr.buffer.write(log.read())
            raise SystemExit(result.returncode)


def run(root: Path, config: dict) -> None:
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        sources = sorted(root.glob(config["rtl"]))
        if not sources:
            raise SystemExit("the published circuit sources are missing")
        for rom in config["roms"]:
            (work / rom).symlink_to((root / rom).resolve(strict=True))
        logged(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                *config["compile_flags"],
                "-o",
                work / "example.vvp",
                *sources,
                root / config["testbench"],
            ],
            work,
        )
        receipt = work / "completion.json"
        for selector, line in enumerate(config["expected_lines"]):
            receipt.unlink(missing_ok=True)
            logged(
                [
                    "vvp",
                    work / "example.vvp",
                    f"+seed={selector}",
                    "+period_ps=10001",
                    "+no_vcd",
                ],
                work,
            )
            done = json.loads(receipt.read_bytes())
            if (
                (done.get("status"), done.get("units"), done.get("unit"))
                != ("pass", config["units"], config["unit"])
                or not isinstance(done.get("duration_ps"), int)
                or done["duration_ps"] <= 0
            ):
                raise SystemExit("public replay did not report the expected work")
            print(line, flush=True)


if __name__ == "__main__":
    script = Path(__file__).resolve()
    run(script.parents[1], json.loads(script.with_name("example.json").read_bytes()))
