"""Command-driver judge workload for swerv-eh1 (swerv_wrapper)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PASS_MSG = (
    "SWERV_DCCM_SIGNATURE_PASS words=64 dccm_read_write_banks=8 "
    "icache_data_read_banks=16 icache_tag_read_banks=4"
)


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


CLKGATE_MODELS = """
module CLKGATE_X1 (input CK, input E, output GCK);
  reg iq;
  always @(CK or E) if (!CK) iq <= E;
  assign GCK = CK & iq;
endmodule
module CLKGATE_X2 (input CK, input E, output GCK);
  reg iq;
  always @(CK or E) if (!CK) iq <= E;
  assign GCK = CK & iq;
endmodule
module CLKGATE_X4 (input CK, input E, output GCK);
  reg iq;
  always @(CK or E) if (!CK) iq <= E;
  assign GCK = CK & iq;
endmodule
module CLKGATE_X8 (input CK, input E, output GCK);
  reg iq;
  always @(CK or E) if (!CK) iq <= E;
  assign GCK = CK & iq;
endmodule
"""


def _generate_cells(libs: list[str], work: Path) -> Path:
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    lines.append("write_verilog -noattr -norename cells.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    cells = work / "cells.v"
    with cells.open("a") as fh:
        fh.write(CLKGATE_MODELS)
    return cells


def _patch_example(source: str, period_ps: int, max_cycles: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    text = source.replace("timeunit 1ns;", "timeunit 1ps;")
    clk_old = "  parameter realtime CORE_PERIOD_NS = 2.0;\n  always #(CORE_PERIOD_NS/2.0) clk = !clk;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing CORE_PERIOD_NS clock generator in gate/example.sv")
    text = text.replace(
        clk_old,
        f"  always begin #{half_lo} clk = 1'b1; #{half_hi} clk = 1'b0; end\n"
        f"  initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, mf10_example.dut);\n"
        f"  end",
    )
    text = text.replace("repeat (30000) @(negedge clk);", f"repeat ({max_cycles}) @(negedge clk);")
    pass_old = f'          $display("{PASS_MSG}");\n          $finish;'
    if text.count(pass_old) != 1:
        raise RuntimeError("missing SWERV_DCCM_SIGNATURE_PASS display in gate/example.sv")
    text = text.replace(
        pass_old,
        f'          $display("{PASS_MSG}");\n'
        f"          @(negedge clk);\n"
        f'          $display("FC_DURATION_PS=%0d", $time);\n'
        f"          $finish;",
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

    gate = kit_root / "gate"
    with tempfile.TemporaryDirectory(prefix="fc-swerv-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        tb = work / "example.sv"
        tb.write_text(
            _patch_example((gate / "example.sv").read_text(), period_ps, max_cycles, trace_path)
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
                "mf10_example",
                "--Mdir",
                str(mdir),
                "-j",
                "4",
                "-Wno-fatal",
                "+define+OPENROAD_CLKGATE",
                "+1364-2005ext+v",
                str(gate / "traffic.sv"),
                str(tb),
                str(cells),
                str(netlist),
                *(str(p) for p in sorted(gate.glob("fakeram45_*.v"))),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            [str(mdir / "Vmf10_example"), f"+rom={gate / 'rom.hex'}"],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0 or out.splitlines().count(PASS_MSG) != 1:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"swerv-eh1 firmware failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from swerv simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 1,
                "words": 64,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
