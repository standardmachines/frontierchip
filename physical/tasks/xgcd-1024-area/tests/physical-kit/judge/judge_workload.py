"""Command-driver judge workload for xgcd-1024 (GcdWrapper)."""

from __future__ import annotations

import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

PASS_MSG = "XGCD verified six JTAG completions and signed Bezout identities"


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_extra_cells(libs: list[str], shipped_cells: list[Path], work: Path) -> Path:
    """Emit Liberty fallback models only for SKY130 cells absent from sim/sky130/cells."""
    defined: set[str] = set()
    for path in shipped_cells:
        defined.update(re.findall(r"(?m)^\s*module\s+([A-Za-z_]\w*)\b", path.read_text(errors="replace")))
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    for mod in sorted(defined):
        lines.append(f"delete {mod}")
    lines.append("write_verilog -noattr -norename cells_extra.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells_extra.v"


def _prepare_netlist(netlist: Path, work: Path) -> Path:
    """Hoist late normalized_inv_* wire declarations if present (e.g. raw mapped netlist)."""
    marker = b"   // Internal wires\n"
    raw_lines = netlist.read_bytes().splitlines(keepends=True)
    late_decls = [ln for ln in raw_lines if ln.startswith(b"  wire normalized_inv_")]
    if not late_decls or marker not in raw_lines:
        return netlist
    out = work / "netlist_prepared.v"
    with out.open("wb") as sink:
        inserted = False
        for ln in raw_lines:
            if ln == marker and not inserted:
                inserted = True
                sink.write(ln)
                sink.writelines(late_decls)
            elif ln.startswith(b"  wire normalized_inv_"):
                continue
            else:
                sink.write(ln)
    return out


def _render_tb(core_ps: int, jtag_ps: int, trace_path: Path) -> str:
    core_lo = core_ps // 2
    core_hi = core_ps - core_lo
    jtag_lo = jtag_ps // 2
    jtag_hi = jtag_ps - jtag_lo
    t0 = min(core_lo, jtag_lo)
    sample_wait = max(1, jtag_lo // 2)
    return f"""`timescale 1ps/1ps
module xgcd_workload;
  reg clk = 1'b0, jtag_tck = 1'b0, rst_n = 1'b0;
  reg [37:0] io_in_rest = 38'b0;
  wire [37:0] io_in = {{io_in_rest[37:30], jtag_tck, io_in_rest[28:0]}};
  wire [37:0] io_oeb, io_out;

  GcdWrapper dut (
    .clk(clk), .rst_n(rst_n), .io_in(io_in), .io_oeb(io_oeb), .io_out(io_out)
  );

  initial begin
    $dumpfile({json.dumps(str(trace_path))});
    $dumpvars(0, xgcd_workload.dut);
  end

  initial begin
    #{t0};
    forever begin clk = 1'b1; #{core_hi}; clk = 1'b0; #{core_lo}; end
  end

  initial begin
    #{t0};
    forever begin jtag_tck = 1'b1; #{jtag_hi}; jtag_tck = 1'b0; #{jtag_lo}; end
  end

  integer fd, output_fd, index, n, poll;
  reg [1023:0] a, b;
  reg [2048:0] result, unused;
  string vector_file, output_file;

  // Synchronize TMS/TDI to continuous TCK; keep TMS=0 (Run-Test/Idle) when idle.
  task tick(input logic tms, input logic tdi, output logic tdo);
    begin
      @(negedge jtag_tck);
      io_in_rest[32] = tms;
      io_in_rest[28] = tdi;
      #({sample_wait});
      tdo = io_out[13];
      @(posedge jtag_tck);
    end
  endtask

  task step(input logic tms);
    logic ignored;
    tick(tms, 1'b0, ignored);
  endtask

  task scan(input logic instruction, input integer count, input logic [2048:0] data,
            output logic [2048:0] observed);
    integer i;
    logic bit_out;
    observed = 0;
    step(1'b1); if (instruction) step(1'b1);
    step(1'b0); step(1'b0);
    for (i = 0; i < count; i = i + 1) begin
      tick(i == count - 1, data[i], bit_out);
      observed[i] = bit_out;
    end
    step(1'b1); step(1'b0); step(1'b0);
    // Park TMS=0 so continuous TCK keeps TAP in Run-Test/Idle during core polling.
    @(negedge jtag_tck);
    io_in_rest[32] = 1'b0;
    io_in_rest[28] = 1'b0;
  endtask

  task ir(input logic [4:0] command);
    scan(1'b1, 5, command, unused);
  endtask

  task op(input logic [2:0] opcode);
    ir(5'h09);
    scan(1'b0, 3, opcode, unused);
  endtask

  initial begin
    if (!$value$plusargs("inputs=%s", vector_file) || !$value$plusargs("trace=%s", output_file))
      $fatal(1, "supply +inputs=... and +trace=...");
    fd = $fopen(vector_file, "r");
    output_fd = $fopen(output_file, "w");
    if (!fd || !output_fd) $fatal(1, "cannot open workload");
    for (index = 0; index < 6; index = index + 1) begin
      n = $fscanf(fd, "%h %h", a, b);
      if (n != 2) $fatal(1, "missing operands");
      rst_n = 1'b0;
      io_in_rest = 38'b0;
      repeat (8) step(1'b1);
      rst_n = 1'b1;
      io_in_rest[27] = 1'b1;
      repeat (6) step(1'b1);
      step(1'b0);
      ir(5'h0a); scan(1'b0, 2, 0, unused);
      ir(5'h08); scan(1'b0, 2049, {{1'b0, b, a}}, unused);
      op(3'h1);
      result = '0;
      for (poll = 0; poll < 4 && result[2048] !== 1'b1; poll = poll + 1) begin
        repeat (4096) @(posedge clk);
        op(3'h2);
        ir(5'h08);
        scan(1'b0, 2049, 0, result);
      end
      if (result[2048] !== 1'b1 || $isunknown(result)) $fatal(1, "invalid completion");
      $fdisplay(output_fd, "%0d %h", index, result);
    end
    $fclose(output_fd);
    $fclose(fd);
    @(negedge clk);
    $display("FC_DURATION_PS=%0d", $time);
    $finish;
  end
endmodule
"""


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    core_ps = int(os.environ["FC_PERIOD_PS"])
    clock_periods = json.loads(os.environ["FC_CLOCK_PERIODS_JSON"])
    jtag_ps = int(clock_periods["io_in[29]"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    inputs = kit_root / "workload/collection_inputs.hex"
    verify = runpy.run_path(str(kit_root / "workload/workload.py"))["verify"]

    shipped_cells = sorted((kit_root / "sim/sky130/cells").glob("*/*_[0-9]*.v"))

    with tempfile.TemporaryDirectory(prefix="fc-xgcd-") as tmp:
        work = Path(tmp)
        extra_cells = _generate_extra_cells(libs, shipped_cells, work)
        prepared_netlist = _prepare_netlist(netlist, work)
        tb = work / "xgcd_tb.sv"
        tb.write_text(_render_tb(core_ps, jtag_ps, trace_path))
        exe = work / "replay.vvp"
        out_hex = work / "output.hex"
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-grelative-include",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-s",
                "xgcd_workload",
                "-o",
                str(exe),
                *(str(p) for p in shipped_cells),
                str(extra_cells),
                str(prepared_netlist),
                str(tb),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            ["vvp", str(exe), f"+inputs={inputs}", f"+trace={out_hex}"],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        try:
            if proc.returncode != 0:
                raise ValueError(f"xgcd simulation exited {proc.returncode}")
            jobs = inputs.read_text().splitlines()
            rows = out_hex.read_text().splitlines()
            if len(jobs) != 6 or len(rows) != 6:
                raise ValueError("expected six input pairs and six JTAG observations")
            for idx, (job, row) in enumerate(zip(jobs, rows, strict=True)):
                op_a, op_b = (int(field, 16) for field in job.split())
                pos, encoded = row.split()
                if int(pos) != idx:
                    raise ValueError("missing or reordered JTAG observation")
                verify(op_a, op_b, int(encoded, 16))
        except (ValueError, OSError) as exc:
            _write_completion(
                completion_path,
                {"status": "fail", "reason": str(exc), "stdout": out[-2000:]},
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from xgcd simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 6,
                "completions": 6,
                "duration_ps": int(m.group(1)),
                "stdout": PASS_MSG,
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
