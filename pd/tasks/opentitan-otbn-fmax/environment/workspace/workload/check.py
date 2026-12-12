"""Run the public OTBN arithmetic program against the mapped gates at the task's clocks."""

import argparse
import json
import os
import re
import shlex
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOCKS = ("clk_i", "clk_edn_i", "clk_otp_i")


def periods(sdc: Path) -> dict[str, int]:
    text = sdc.read_text()
    selected_ps = os.environ.get("FC_PRIMARY_PERIOD_PS", "10000")
    if not re.fullmatch(r"[0-9]+", selected_ps) or not 2 <= int(selected_ps) < 2**63:
        raise ValueError("invalid primary OTBN clock period in picoseconds")
    primary_ns = format(Decimal(selected_ps) / 1000, "f")
    text = text.replace("-period $fc_primary_period ", f"-period {primary_ns} ")
    clocks = {}
    for name, ns, port in re.findall(
        r"^create_clock -name (\w+) -period ([\d.]+) \[get_ports (\w+)\]$",
        text,
        re.MULTILINE,
    ):
        ps = Decimal(ns) * 1000
        if name != port or name in clocks or ps != int(ps) or ps < 2:
            raise ValueError(f"invalid public clock {name}")
        clocks[name] = int(ps)
    if set(clocks) != set(CLOCKS):
        raise ValueError("expected the OTBN primary, EDN and OTP clocks")
    return clocks


def compiler_config(work: Path) -> Path:
    """Keep every VVP event. Pruning dead events is quadratic on this flattened netlist."""
    base = Path(
        subprocess.check_output(["iverilog-vpi", "--install-dir"], text=True).strip()
    )
    target = work / "ivl"
    target.mkdir()
    for original in base.iterdir():
        installed = target / original.name
        if original.name == "vvp.conf":
            config = original.read_text().splitlines()
            installed.write_text(
                "\n".join(row for row in config if row.strip() != "functor:nodangle")
                + "\n"
            )
        elif original.name in {"ivl", "ivlpp"}:
            # OSS CAD Suite locates its runtime relative to the original launcher path.
            installed.write_text(
                "#!/bin/sh\nexec " + shlex.quote(str(original)) + ' "$@"\n'
            )
            installed.chmod(0o700)
        else:
            installed.symlink_to(original)
    return target


def check(netlist: Path) -> None:
    clocks = periods(ROOT / "constraints.sdc")
    with tempfile.TemporaryDirectory(prefix="otbn-workload-") as folder:
        work = Path(folder)
        subprocess.run(
            [
                "iverilog",
                "-B" + str(compiler_config(work)),
                "-g2012",
                "-s",
                "tb",
                "-o",
                "arithmetic.vvp",
                ROOT / "cells.v",
                ROOT / "fakeram45_2048x39.v",
                netlist.resolve(strict=True),
                ROOT / "workload/arithmetic/tb.sv",
            ],
            cwd=work,
            check=True,
        )
        args = [f"+period_ps={clocks['clk_i']}"]
        args.extend(f"+{name}_period_ps={clocks[name]}" for name in CLOCKS[1:])
        subprocess.run(
            ["vvp", "arithmetic.vvp", *args, "+max_cycles=30000", "+no_vcd"],
            cwd=work,
            check=True,
        )
        receipt = json.loads((work / "completion.json").read_text())
    expected = {
        "status": "pass",
        "unit": "arithmetic_job",
        "units": 1,
        "instructions": 31,
        "checked_words": 48,
    }
    if any(
        type(receipt.get(k)) is not type(v) or receipt[k] != v
        for k, v in expected.items()
    ):
        raise ValueError("the public arithmetic job did not complete its checks")
    if type(receipt.get("duration_ps")) is not int or receipt["duration_ps"] <= 0:
        raise ValueError("missing elapsed arithmetic work")
    print(
        f"OTBN arithmetic passed ({receipt['units']} job, {receipt['instructions']} instructions, "
        f"{receipt['checked_words']} checked words)"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netlist", type=Path, default=ROOT / "mapped.v")
    check(parser.parse_args().netlist)
