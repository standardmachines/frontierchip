"""Exercise the public VGA controller with two complete Wishbone-backed display frames."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path.cwd()
BENCH = ROOT / "freecores/bench/verilog"
RTL = ROOT / "chipbench/flow/designs/nangate45/vga_lcd/rtl"
PASS = "VGA checked 2 frames, 64 lines, 4096 RGB pixels and 4096 framebuffer words"


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"released VGA source no longer matches {old!r}")
    return source.replace(old, new)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rich-pixels", action="store_true", help="probe horizontal pixel order"
    )
    parser.add_argument(
        "--corrupt-pixel", action="store_true", help="inject a framebuffer fault"
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        top = (ROOT / "gate/test_bench_top.v").read_text()
        begin = "// HERE IS WHERE THE TEST CASES GO"
        end = "// Sync Monitor"
        if top.count(begin) != 1 or top.count(end) != 1:
            raise ValueError("could not identify the FreeCores bench stimulus")
        start, stop = top.index(begin), top.index(end)
        top = top[:start] + "display_two_frames;\n $finish;\n end\n" + top[stop:]
        top = replace_once(top, "wb_slv #(24)", "wb_slv #(13)")
        top = replace_once(
            top, '`include "tests.v"', (root / "two_frames.vh").read_text()
        )
        (work / "controller.v").write_text(top)
        model = (BENCH / "wb_slv_model.v").read_text()
        # The published model gives its delay argument two conflicting widths.
        (work / "slave.v").write_text(
            replace_once(model, "input dly;\n\nreg [5:0] dly;", "input [5:0] dly;")
        )
        subprocess.run(
            [
                "iverilog",
                "-g2005",
                "-s",
                "test",
                "-o",
                "controller",
                "-Ptest.WB_PERIOD_NS=4.8",
                "-Ptest.PCLK_C=30",
                "-I",
                BENCH,
                "-I",
                RTL,
                work / "controller.v",
                *(
                    BENCH / f"{name}.v"
                    for name in ("sync_check", "wb_b3_check", "wb_mast_model")
                ),
                work / "slave.v",
                *sorted(RTL.glob("*.v")),
                RTL.parent / "macro.v",
            ],
            cwd=work,
            check=True,
        )
        flags = []
        if args.rich_pixels:
            flags.append("+rich_pixels")
        if args.corrupt_pixel:
            flags.append("+corrupt_pixel")
        result = subprocess.run(
            ["vvp", "-n", "controller", *flags],
            cwd=work,
            capture_output=True,
            text=True,
            timeout=120,
        )
        print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="")
        errors = re.search(r"\b(?:error|fatal)\b", result.stdout + result.stderr, re.I)
        if result.returncode or errors or result.stdout.splitlines().count(PASS) != 1:
            raise SystemExit("VGA framebuffer replay failed")


if __name__ == "__main__":
    main()
