"""Command-driver judge workload for opencores-jpeg-encoder (jpeg_encoder)."""

from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

GOLDEN_TOKENS = [
    "TOKEN 0 0 000", "TOKEN 0 0 000", "TOKEN 0 0 000", "TOKEN 0 0 000",
    "TOKEN 0 6 7d9", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 5 7ee", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 0 000", "TOKEN 0 0 000", "TOKEN 0 0 000", "TOKEN 0 0 000",
    "TOKEN 0 5 7e4", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 3 7fa", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 6 7c6", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 6 7db", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 4 7f0", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 3 006", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 6 7d2", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 5 7e7", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 2 7fc", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
    "TOKEN 0 5 012", "TOKEN 0 3 7fa", "TOKEN 0 2 7fc", "TOKEN 0 0 000",
]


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


def _render_tb(npixels: int, period_ps: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    return f"""`timescale 1ps/1ps
module tb;
  reg clk = 0, rst = 0, ena = 1, dstrb = 0;
  reg [7:0] din = 0;
  wire [5:0] qnt_cnt;
  wire [3:0] size, rlen;
  wire [11:0] amp;
  wire douten;
  reg [7:0] qnt[0:63], pixels[0:{npixels - 1}];
  wire [7:0] qnt_val = qnt[qnt_cnt];
  jpeg_encoder dut(.*);

  always begin
    #{half_lo} clk = 1'b1;
    #{half_hi} clk = 1'b0;
  end

  always @(negedge clk)
    if (rst && douten === 1'b1)
      $display("TOKEN %01h %01h %03h", rlen, size, amp);

  integer i, j;
  initial begin
    $dumpfile({json.dumps(str(trace_path))});
    $dumpvars(0, tb.dut);
    $readmemh("table.hex", qnt);
    $readmemh("pixels.hex", pixels);
    repeat (8) @(negedge clk);
    rst = 1;
    for (i = 0; i < {npixels}; i = i + 64) begin
      dstrb = 1;
      @(negedge clk);
      dstrb = 0;
      for (j = 0; j < 64; j = j + 1) begin
        din = pixels[i + j];
        @(negedge clk);
      end
    end
    din = 0;
    repeat (402) @(negedge clk);
    $display("FC_DURATION_PS=%0d", $time);
    $finish;
  end
endmodule
"""


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    src = (kit_root / "workload/sample.bin").read_bytes()
    width, height = struct.unpack_from("<HH", src, 4)
    if src[:4] != b"JPG1" or not width or not height or width % 8 or height % 8 or len(src) != 72 + width * height:
        raise ValueError("invalid JPG1 sample")
    pix = [
        src[72 + (row + y) * width + col + x] ^ 128
        for row in range(0, height, 8)
        for col in range(0, width, 8)
        for y in range(8)
        for x in range(8)
    ]

    with tempfile.TemporaryDirectory(prefix="fc-jpeg-") as tmp:
        work = Path(tmp)
        (work / "pixels.hex").write_text("".join(f"{v:02x}\n" for v in pix))
        (work / "table.hex").write_text("".join(f"{v:02x}\n" for v in src[8:72]))
        cells = _generate_cells(libs, work)
        tb = work / "tb.sv"
        tb.write_text(_render_tb(len(pix), period_ps, trace_path))
        exe = work / "gate.vvp"
        subprocess.run(
            ["iverilog", "-g2012", "-s", "tb", "-o", str(exe), str(tb), str(cells), str(netlist)],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            ["vvp", str(exe)],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        tokens = [line for line in out.splitlines() if line.startswith("TOKEN ")]
        if proc.returncode != 0 or tokens != GOLDEN_TOKENS:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"JPEG coefficient mismatch ({len(tokens)} tokens, expected {len(GOLDEN_TOKENS)})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from jpeg simulation")
        summary = f"{len(pix) // 64} image blocks, {len(tokens)} valid coefficient tokens"
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": len(pix) // 64,
                "blocks": len(pix) // 64,
                "tokens": len(tokens),
                "duration_ps": int(m.group(1)),
                "stdout": summary,
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
