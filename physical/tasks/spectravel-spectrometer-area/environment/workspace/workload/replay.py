"""Run the issued RTL or placement-free mapped DUT and independently verify all spectrum words."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path


def check_words(log: str, expected: list[int]) -> None:
    """Require exact ordered observations and one terminal marker after all 128 words."""
    if len(expected) != 128:
        raise ValueError("expected 128 spectrum words")
    records = [s for s in log.splitlines() if s.startswith("SPECTRAVEL_")]
    if len(records) != 129 or records[-1] != "SPECTRAVEL_COMPLETE 128":
        raise ValueError("missing or extra spectrum observations or completion")
    for i, (s, want) in enumerate(zip(records[:128], expected, strict=True)):
        word = re.fullmatch(r"SPECTRAVEL_WORD (0|[1-9][0-9]*) ([0-9a-fA-F]{4})", s)
        if not word or int(word[1]) != i or int(word[2], 16) != want:
            raise ValueError(f"invalid or mismatched spectrum word at bin {i}")


def replay(public: Path, mapped: bool) -> None:
    mode = "mapped" if mapped else "rtl"
    source = (
        ["technology/functional.v", "mapped/netlist.v"]
        if mapped
        else [
            "-DSIM",
            "rtl/defines.v",
            "workload/user_proj_example_sim.v",
            "rtl/user_project_wrapper.v",
        ]
    )
    expected = [
        int(s, 16) for s in (public / "workload/GoldenData.txt").read_text().split()
    ]
    with tempfile.TemporaryDirectory() as work:
        image = str(Path(work) / "spectrum.vvp")
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-DUSE_POWER_PINS",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-Irtl",
                "-Iworkload",
                "-s",
                "spectrum_replay",
                "-o",
                image,
                *source,
                "workload/replay_tb.sv",
            ],
            cwd=public,
            timeout=300,
            check=True,
        )
        result = subprocess.run(
            ["vvp", image], cwd=public, capture_output=True, text=True, timeout=600
        )
        if result.returncode:
            details = (result.stdout + result.stderr)[-500:]
            raise ValueError(f"{mode} replay failed ({result.returncode}): {details}")
        check_words(result.stdout, expected)
    print(f"SPECTRAVEL {mode} PASS 128")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=["both", "mapped", "rtl"], default="both", nargs="?"
    )
    args = parser.parse_args()
    public = Path(__file__).resolve().parents[1]
    if args.mode in {"rtl", "both"}:
        replay(public, mapped=False)
    if args.mode in {"mapped", "both"}:
        replay(public, mapped=True)
