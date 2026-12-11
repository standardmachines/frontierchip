"""Command-driver judge workload for verigpu-four-core (gpu_card)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PASS_MSG = "VeriGPU four-core arithmetic and 12 bank readbacks verified"


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_cells(libs: list[str], work: Path) -> Path:
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    lines.append("write_verilog -noattr -norename cells.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells.v"


def _patch_probe(source: str, period_ps: int, trace_path: Path, kernel_hex: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    text = source
    clk_old = "  always #3 clk=~clk;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing hardcoded #3 clock in workload/probe.sv")
    text = text.replace(
        clk_old,
        f"  always begin #{half_lo} clk = 1'b1; #{half_hi} clk = 1'b0; end\n"
        f"  initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, copy_and_kernel.dut);\n"
        f"  end",
    )
    text = text.replace('"kernel.hex"', json.dumps(str(kernel_hex)))
    done_old = f'    $display("{PASS_MSG}");$finish;'
    if text.count(done_old) != 1:
        raise RuntimeError("missing completion display in workload/probe.sv")
    text = text.replace(
        done_old,
        f'    $display("{PASS_MSG}");\n'
        f"    @(negedge clk);\n"
        f'    $display("FC_DURATION_PS=%0d", $time);\n'
        f"    $finish;",
    )
    return "`timescale 1ps/1ps\n" + text


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    with tempfile.TemporaryDirectory(prefix="fc-verigpu-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        tb = work / "probe.sv"
        tb.write_text(
            _patch_probe(
                (kit_root / "workload/probe.sv").read_text(),
                period_ps,
                trace_path,
                kit_root / "workload/kernel.hex",
            )
        )
        exe = work / "check.vvp"
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "copy_and_kernel",
                "-o",
                str(exe),
                str(tb),
                str(kit_root / "technology/small_mem.sv"),
                str(cells),
                str(netlist),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            ["vvp", str(exe)],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env={**os.environ, "LC_ALL": "C"},
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0 or PASS_MSG not in out.splitlines():
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"verigpu-four-core kernel failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from verigpu simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 4,
                "lanes": 4,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
