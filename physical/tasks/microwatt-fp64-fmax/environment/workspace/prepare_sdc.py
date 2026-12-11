"""Issue Microwatt fixed-period constraints and the source-coupled Fmax clock.

The ORFS constraints express the core I/O budget as 20% of the original 15 ns
clock. The board budget stays at 3.0 ns when the physical and virtual core
clocks change together. The alternate reset is an exposed synchronous input.
"""

import argparse
import hashlib
from pathlib import Path

# OpenROAD-flow-scripts at bc334a4aa4093a61080a56f4eb50087bd185dd23.
SOURCE_PATH = Path("flow/designs/sky130hd/microwatt/constraint.sdc")
SOURCE_SHA256 = "3c3b82c291268772724e3292c2f919d3ac310ecc73c5e7baa8416c0af40d21a2"


def issue_sdc(source: Path, periods_fs: list[int], output: Path) -> None:
    upstream = source.read_bytes()
    if hashlib.sha256(upstream).hexdigest() != SOURCE_SHA256:
        raise ValueError(f"expected pinned ORFS {SOURCE_PATH}")
    if any(period <= 0 for period in periods_fs):
        raise ValueError("core clock periods must be positive femtoseconds")

    # The pinned preamble defines the physical/virtual core clocks and variables
    # used by the remaining constraints. Retain their names and later references.
    prefix, clocks = upstream.decode("ascii").split("set clk_name ext_clk\n", 1)
    original, suffix = clocks.split(
        "create_clock -name $clk_io_name -period $clk_period\n", 1
    )
    nominal_ns = next(
        line.removeprefix("set clk_period ")
        for line in original.splitlines()
        if line.startswith("set clk_period ")
    )
    suffix = suffix.replace("[expr $clk_period * $clk_io_pct]", "3.0").replace(
        "# alt_reset is considered constant and shouldn't need constraining",
        "# The alternate-reset port feeds an ext_clk flip-flop.\n"
        "set_input_delay 3.0 -clock $clk_io_name [get_ports alt_reset]",
    )
    output.mkdir(parents=True, exist_ok=True)

    def write(name: str, period_ns: str, declaration: str = "") -> None:
        clocks = (
            "set clk_name ext_clk\n"
            "set clk_io_name vclk_ext_clk\n"
            f"{declaration}"
            f"create_clock -name ext_clk -period {period_ns} [get_ports ext_clk]\n"
            f"create_clock -name vclk_ext_clk -period {period_ns}\n"
        )
        (output / name).write_bytes((prefix + clocks + suffix).encode("ascii"))

    write(
        "fmax.sdc",
        "$fc_primary_period",
        "set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? "
        "$::env(FC_PRIMARY_PERIOD_PS) * 0.001 : " + nominal_ns + "}]\n",
    )
    for period in periods_fs:
        ns, remainder = divmod(period, 1_000_000)
        fraction = f"{remainder:06d}".rstrip("0") or "0"
        write(f"{period}fs.sdc", f"{ns}.{fraction}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, required=True, help=f"pinned ORFS {SOURCE_PATH}"
    )
    parser.add_argument("--period-fs", type=int, nargs="+", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    issue_sdc(args.source, args.period_fs, args.output_dir)
