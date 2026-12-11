"""Command-driver judge workload for opencores-vga-lcd (vga_enh_top)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PASS_MSG = "VGA checked 2 frames, 64 lines, 4096 RGB pixels and 4096 framebuffer words"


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


def _render_tb(wb_ps: int, pclk_ps: int, max_cycles: int, trace_path: Path) -> str:
    wb_lo = wb_ps // 2
    wb_hi = wb_ps - wb_lo
    pclk_lo = pclk_ps // 2
    pclk_hi = pclk_ps - pclk_lo
    t0 = min(wb_lo, pclk_lo)
    timeout_ps = max_cycles * wb_ps
    return f"""`timescale 1ps/1ps
module tb;
  localparam FRAME_WIDTH = 64, FRAME_HEIGHT = 32, WORDS = FRAME_WIDTH * FRAME_HEIGHT;
  localparam BANK_B = 32'h4000;
  localparam [31:0] CTRL = 32'h0000_0000, HTIM = 32'h0000_0008, VTIM = 32'h0000_000c,
                    HVLEN = 32'h0000_0010, VBARA = 32'h0000_0014, VBARB = 32'h0000_0018;
  reg clk = 1'b0, pclk_i = 1'b0, rst = 1'b0;

  initial begin
    $dumpfile({json.dumps(str(trace_path))});
    $dumpvars(0, tb.dut);
  end
  initial begin
    #{t0};
    forever begin clk = 1'b1; #{wb_hi}; clk = 1'b0; #{wb_lo}; end
  end
  initial begin
    #{t0};
    forever begin pclk_i = 1'b1; #{pclk_hi}; pclk_i = 1'b0; #{pclk_lo}; end
  end

  reg [31:0] wbs_adr = 0, wbs_dat_i = 0;
  reg [3:0] wbs_sel = 4'hf;
  reg wbs_we = 0, wbs_stb = 0, wbs_cyc = 0;
  wire [31:0] wbs_dat_o, wbm_adr, wbm_dat_i;
  wire [3:0] wbm_sel;
  wire [2:0] wbm_cti;
  wire [1:0] wbm_bte;
  wire wbs_ack, wbs_rty, wbs_err, wbm_we, wbm_stb, wbm_cyc, wbm_ack, wb_inta;
  wire hsync, vsync, csync, blanc;
  wire [7:0] red, green, blue;

  reg [31:0] mem [0:8191];
  assign wbm_ack = wbm_cyc & wbm_stb;
  assign wbm_dat_i = mem[wbm_adr[14:2]];

  vga_enh_top dut (
    .wb_clk_i(clk), .wb_rst_i(1'b0), .rst_i(rst), .wb_inta_o(wb_inta),
    .wbs_adr_i(wbs_adr[11:0]), .wbs_dat_i(wbs_dat_i), .wbs_dat_o(wbs_dat_o),
    .wbs_sel_i(wbs_sel), .wbs_we_i(wbs_we), .wbs_stb_i(wbs_stb), .wbs_cyc_i(wbs_cyc),
    .wbs_ack_o(wbs_ack), .wbs_rty_o(wbs_rty), .wbs_err_o(wbs_err),
    .wbm_adr_o(wbm_adr), .wbm_dat_i(wbm_dat_i), .wbm_sel_o(wbm_sel),
    .wbm_we_o(wbm_we), .wbm_stb_o(wbm_stb), .wbm_cyc_o(wbm_cyc),
    .wbm_cti_o(wbm_cti), .wbm_bte_o(wbm_bte), .wbm_ack_i(wbm_ack), .wbm_err_i(1'b0),
    .clk_p_i(pclk_i), .hsync_pad_o(hsync), .vsync_pad_o(vsync),
    .csync_pad_o(csync), .blank_pad_o(blanc),
    .r_pad_o(red), .g_pad_o(green), .b_pad_o(blue)
  );

  function [23:0] frame_pixel;
    input integer screen, address;
    reg [7:0] r, g, b;
    integer row;
    begin
      row = address / FRAME_WIDTH;
      r = (row * 17) ^ (screen ? 8'hd3 : 8'h24);
      g = screen ? 8'h09 : 8'hbe;
      b = (row * 61) ^ (screen ? 8'h51 : 8'hf2);
      frame_pixel = {{r, g, b}};
    end
  endfunction

  function [31:0] served_word;
    input integer screen, address;
    reg [7:0] tag;
    begin
      tag = address[7:0] ^ (screen ? 8'ha5 : 8'h5a);
      served_word = {{tag, frame_pixel(screen, address)}};
    end
  endfunction

  task wb_wr1;
    input [31:0] a;
    input [31:0] d;
    begin
      @(negedge clk);
      wbs_adr = a; wbs_dat_i = d; wbs_sel = 4'hf; wbs_we = 1'b1; wbs_cyc = 1'b1; wbs_stb = 1'b1;
      @(posedge clk);
      while (wbs_ack !== 1'b1) @(posedge clk);
      @(negedge clk);
      wbs_cyc = 1'b0; wbs_stb = 1'b0; wbs_we = 1'b0;
    end
  endtask

  reg [WORDS-1:0] read_a, read_b;
  reg monitoring;
  integer word_index;
  reg [31:0] expected_bus_data;
  always @(posedge clk) begin
    if (monitoring && wbm_cyc && wbm_stb && wbm_ack) begin
      if (wbm_we !== 0 || wbm_sel !== 4'hf || wbm_adr[1:0] !== 2'b00 || ^wbm_adr === 1'bx)
        $fatal(1, "invalid Wishbone framebuffer access");
      word_index = wbm_adr >> 2;
      if (word_index >= 0 && word_index < WORDS) begin
        read_a[word_index] = 1'b1;
        expected_bus_data = served_word(0, word_index);
      end else if (word_index >= BANK_B/4 && word_index < BANK_B/4 + WORDS) begin
        read_b[word_index - BANK_B/4] = 1'b1;
        expected_bus_data = served_word(1, word_index - BANK_B/4);
      end else $fatal(1, "framebuffer access outside both banks at %h", wbm_adr);
      if (wbm_dat_i !== expected_bus_data)
        $fatal(1, "Wishbone read %h expected %h, received %h", wbm_adr, expected_bus_data, wbm_dat_i);
    end
  end

  integer address, screen, x, y;
  reg last_sync, in_line;
  reg [23:0] expected;
  initial begin
    read_a = 0; read_b = 0; monitoring = 0;
    for (address = 0; address < WORDS; address = address + 1) begin
      mem[address] = served_word(0, address);
      mem[BANK_B/4 + address] = served_word(1, address);
    end
    repeat (20) @(negedge clk);
    rst = 1'b1;
    repeat (20) @(negedge clk);
    wb_wr1(CTRL, 32'h0);
    wb_wr1(HTIM, {{8'd3, 8'd7, 16'd63}});
    wb_wr1(VTIM, {{8'd1, 8'd3, 16'd31}});
    wb_wr1(HVLEN, {{16'd159, 16'd43}});
    wb_wr1(VBARA, 32'h0);
    wb_wr1(VBARB, BANK_B);
    monitoring = 1'b1;
    wb_wr1(CTRL, 32'h0000_0721);
    @(posedge vsync);
    last_sync = 1'b1;
    for (screen = 0; screen < 2; screen = screen + 1) begin
      x = 0; y = 0; in_line = 0;
      begin : frame
        forever begin
          @(posedge pclk_i);
          if ((^{{vsync, blanc}}) === 1'bx) $fatal(1, "unknown VGA timing pin");
          if (!last_sync && vsync) disable frame;
          last_sync = vsync;
          if (!blanc) begin
            if (x >= FRAME_WIDTH || y >= FRAME_HEIGHT) $fatal(1, "extra active pixel");
            expected = frame_pixel(screen, FRAME_WIDTH * y + x);
            if ({{red, green, blue}} !== expected)
              $fatal(1, "frame %0d (%0d,%0d) expected %h, received %h", screen, x, y, expected, {{red, green, blue}});
            x = x + 1; in_line = 1'b1;
          end else if (in_line) begin
            if (x != FRAME_WIDTH) $fatal(1, "frame %0d, short line %0d: %0d pixels", screen, y, x);
            y = y + 1; x = 0; in_line = 1'b0;
          end
        end
      end
      if (y != FRAME_HEIGHT || x != 0) $fatal(1, "frame %0d incomplete: %0d lines", screen, y);
      last_sync = 1'b1;
    end
    if ((&read_a) !== 1'b1 || (&read_b) !== 1'b1) $fatal(1, "missing acknowledged framebuffer reads");
    @(negedge clk);
    $display("{PASS_MSG}");
    $display("FC_DURATION_PS=%0d", $time);
    $finish;
  end

  initial begin
    #({timeout_ps});
    $fatal(1, "VGA framebuffer replay timed out");
  end
endmodule
"""


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    wb_ps = int(os.environ["FC_PERIOD_PS"])
    clock_periods = json.loads(os.environ["FC_CLOCK_PERIODS_JSON"])
    pclk_ps = int(clock_periods["clk_p_i"])
    max_cycles = int(os.environ["FC_MAX_CYCLES"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    with tempfile.TemporaryDirectory(prefix="fc-vga-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        tb = work / "tb.sv"
        tb.write_text(_render_tb(wb_ps, pclk_ps, max_cycles, trace_path))
        mdir = work / "obj"
        subprocess.run(
            [
                "verilator",
                "--binary",
                "--timing",
                "--trace", "--trace-underscore",
                "--timescale",
                "1ps/1ps",
                "+1364-2005ext+v",
                "--top-module",
                "tb",
                "-Wno-fatal",
                "-j",
                "4",
                "--Mdir",
                str(mdir),
                str(cells),
                str(kit_root / "chipbench/flow/designs/nangate45/vga_lcd/macro.v"),
                str(netlist),
                str(tb),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            [str(mdir / "Vtb")],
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
                    "reason": f"opencores-vga-lcd replay failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from vga simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 2,
                "frames": 2,
                "pixels": 4096,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
