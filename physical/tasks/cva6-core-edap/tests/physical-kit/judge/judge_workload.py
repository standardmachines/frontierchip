"""Command-driver judge workload for cva6-core (cva6)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_cells(libs: list[str], work: Path) -> Path:
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    # Yosys' writer combines simultaneous clear/preset incorrectly for DFFASRHQNx1_ASAP7_75t_*.
    lines.append("delete DFFASRHQNx1_ASAP7_75t_*")
    lines.append("write_verilog -noattr -norename cells.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells.v"


def _patch_system(source: str, period_ps: int, max_cycles: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    text = source
    clk_old = "always #462 clk = ~clk;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing hardcoded #462 clock in system.sv")
    text = text.replace(
        clk_old,
        f"always begin #{half_lo} clk = 1'b1; #{half_hi} clk = 1'b0; end\n"
        f"  initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, bc05_system.dut);\n"
        f"  end",
    )
    text = text.replace("if (cycles > 30000)", f"if (cycles > {max_cycles})")
    pass_old = (
        '$display("CVA6_BOOT_PASS cycles=%0d reads=%0d beats=%0d",cycles,reads,beats);\n'
        "              $finish;"
    )
    if text.count(pass_old) != 1:
        raise RuntimeError("missing CVA6_BOOT_PASS finish sequence in system.sv")
    text = text.replace(
        pass_old,
        '$display("CVA6_BOOT_PASS cycles=%0d reads=%0d beats=%0d",cycles,reads,beats);\n'
        "              @(negedge clk);\n"
        '              $display("FC_DURATION_PS=%0d", $time);\n'
        "              $finish;",
    )
    return text


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    max_cycles = int(os.environ["FC_MAX_CYCLES"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    with tempfile.TemporaryDirectory(prefix="fc-cva6-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        tb = work / "system.sv"
        tb.write_text(
            _patch_system(
                (kit_root / "workload/system.sv").read_text(),
                period_ps,
                max_cycles,
                trace_path,
            )
        )
        mdir = work / "obj"
        subprocess.run(
            [
                "verilator",
                "--binary",
                "--timing",
                "--trace", "--trace-underscore",
                "--timescale",
                "1ps/1ps",
                "--top-module",
                "bc05_system",
                "-Wno-fatal",
                "+define+SYNTHESIS",
                "-j",
                "4",
                "--Mdir",
                str(mdir),
                str(cells),
                str(kit_root / "workload/asap7_async.sv"),
                str(netlist),
                str(kit_root / "technology/verilog/fakeram7.sv"),
                str(tb),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            [str(mdir / "Vbc05_system"), f"+image={kit_root / 'workload/boot.bin'}"],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0 or "CVA6_BOOT_PASS" not in out:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"cva6-core boot failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from cva6 simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 1,
                "programs": 1,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
