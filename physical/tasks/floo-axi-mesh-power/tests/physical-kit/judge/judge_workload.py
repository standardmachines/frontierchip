"""Command-driver judge workload for floo-axi-mesh (floo_axi_mesh_noc)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGES = [
    "reference/common_cells/src/cc_pkg.sv",
    "reference/axi/src/axi_pkg.sv",
    "reference/FlooNoC/hw/floo_pkg.sv",
    "reference/generated/floo_axi_mesh_noc_pkg.sv",
]

INCLUDES = [
    "reference/FlooNoC/hw/include",
    "reference/axi/include",
    "reference/common_cells/include",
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


def _render_tb(period_ps: int, seed: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    return f"""`timescale 1ps/1ps
// Run all three published AXI scoreboards (uniform=768, transpose=24, hotspot=30) in one VCD.
module tb;
  import floo_axi_mesh_noc_pkg::*;
  localparam int Uniform = 0, Transpose = 1, Hotspot = 2;
  logic clk_i = 0, rst_ni = 0, test_enable_i = 0;
  axi_in_req_t [3:0][3:0] cluster_axi_in_req_i;
  axi_in_rsp_t [3:0][3:0] cluster_axi_in_rsp_o;
  axi_out_req_t [3:0][3:0] cluster_axi_out_req_o;
  axi_out_rsp_t [3:0][3:0] cluster_axi_out_rsp_i;
  axi_out_req_t [3:0] hbm_axi_out_req_o;
  axi_out_rsp_t [3:0] hbm_axi_out_rsp_i;
  int writes[20], reads[20], cross_destination_pairs[16], cycle, mode, transactions;
  int total_writes, total_reads;
  logic [31:0] touched[20];
  logic [15:0] finished, overlapped, active_managers;
  int unsigned seed = {seed};
  bit swap_read_pair = 0, cross_row_hbm = 0;
  bit pattern_done;

  floo_axi_mesh_noc dut (.*);

  always begin
    #{half_lo} clk_i = 1'b1;
    #{half_hi} clk_i = 1'b0;
  end

  initial begin
    $dumpfile({json.dumps(str(trace_path))});
    $dumpvars(0, tb.dut);
  end

  function automatic int destination(input int origin, seq);
    case (mode)
      Uniform: begin
        int visit = seq < 32 ? seq/2 : seq-32;
        int slot = (origin + visit + int'(seed % 16)) % 16;
        if (slot == 15) return 16 + ((origin + int'(cross_row_hbm)) % 4);
        return slot >= origin ? slot + 1 : slot;
      end
      Transpose: return 4*(origin % 4) + origin/4;
      default: return int'(seed % 16);
    endcase
  endfunction

  function automatic logic [47:0] address(input int origin, seq);
    int dest = destination(origin, seq);
    logic [47:0] base = dest < 16 ? 48'(dest) << 16 : 48'h80000000 + (48'(dest-16) << 16);
    return base + 8*(2*origin + (seq % 2));
  endfunction

  function automatic logic [63:0] payload(input int origin, seq);
    return {{32'(seed ^ (32'h4cd3719d * (seq+1))), 32'(origin*8191 + 1237*seq + 42937)}};
  endfunction

  for (genvar e = 0; e < 20; ++e) begin : targets
    wire axi_out_req_t req;
    axi_out_rsp_t rsp;
    if (e < 16) begin
      assign req = cluster_axi_out_req_o[e/4][e%4];
      assign cluster_axi_out_rsp_i[e/4][e%4] = rsp;
    end else begin
      assign req = hbm_axi_out_req_o[e-16];
      assign hbm_axi_out_rsp_i[e-16] = rsp;
    end
    mesh_target #(.Endpoint(e), .WordBits(5)) target (
      .clk(clk_i), .rst_n(rst_ni), .swap_read_pair(swap_read_pair),
      .req(req), .rsp(rsp), .writes(writes[e]), .reads(reads[e]), .touched(touched[e])
    );
  end

  for (genvar origin = 0; origin < 16; ++origin) begin : managers
    axi_in_req_t req;
    wire axi_in_rsp_t rsp = cluster_axi_in_rsp_o[origin/4][origin%4];
    assign cluster_axi_in_req_i[origin/4][origin%4] = req;
    enum logic [1:0] {{Write, WriteResp, ReadPair, Done}} state;
    logic aw_done, w_done;
    int pair_base, write_pos, issued, received, read_age;
    axi_in_id_t id;
    always_comb begin
      id = axi_in_id_t'(seed ^ origin ^ (pair_base / 2));
      req = '0;
      req.aw_valid = state == Write && !aw_done;
      req.aw.id = id; req.aw.addr = address(origin, pair_base+write_pos);
      req.aw.size = 3; req.aw.burst = 1;
      req.w_valid = state == Write && !w_done;
      req.w.data = payload(origin, pair_base+write_pos); req.w.strb = '1; req.w.last = 1;
      req.b_ready = state == WriteResp && (cycle+origin)%3 != 0;
      req.ar_valid = state == ReadPair && issued < 2;
      req.ar.id = id; req.ar.addr = address(origin, pair_base+issued);
      req.ar.size = 3; req.ar.burst = 1;
      req.r_ready = state == ReadPair && (issued == 2 || read_age > 24) && (cycle+origin)%4 != 0;
    end
    always_ff @(posedge clk_i) begin
      if (!rst_ni) begin
        state <= active_managers[origin] ? Write : Done;
        pair_base <= 0; write_pos <= 0; aw_done <= 0; w_done <= 0;
        issued <= 0; received <= 0; read_age <= 0;
        finished[origin] <= !active_managers[origin];
        overlapped[origin] <= 0;
        cross_destination_pairs[origin] <= 0;
      end else begin
        case (state)
          Write: begin
            if (req.aw_valid && rsp.aw_ready) aw_done <= 1;
            if (req.w_valid && rsp.w_ready) w_done <= 1;
            if ((aw_done || rsp.aw_ready) && (w_done || rsp.w_ready)) state <= WriteResp;
          end
          WriteResp: if (req.b_ready && rsp.b_valid) begin
            if (rsp.b.id !== id || rsp.b.resp !== 0) $fatal(1, "source %0d bad B", origin);
            aw_done <= 0; w_done <= 0;
            if (write_pos == 0) begin write_pos <= 1; state <= Write; end
            else begin state <= ReadPair; issued <= 0; received <= 0; read_age <= 0; end
          end
          ReadPair: begin
            if (issued > 0) read_age <= read_age + 1;
            if (req.ar_valid && rsp.ar_ready) begin
              issued <= issued + 1;
              if (issued == 1 && received == 0 && !(req.r_ready && rsp.r_valid)) overlapped[origin] <= 1;
            end
            if (req.r_ready && rsp.r_valid) begin
              if (received >= issued || rsp.r.id !== id || rsp.r.resp !== 0 || !rsp.r.last ||
                  rsp.r.data !== payload(origin, pair_base+received))
                $fatal(1, "source %0d bad ordered R at sequence %0d", origin, pair_base+received);
              received <= received + 1;
              if (received == 1) begin
                if (destination(origin, pair_base) != destination(origin, pair_base+1))
                  cross_destination_pairs[origin] <= cross_destination_pairs[origin] + 1;
                if (pair_base+2 == transactions) begin finished[origin] <= 1; state <= Done; end
                else begin pair_base <= pair_base + 2; write_pos <= 0; state <= Write; end
              end
            end
          end
          Done: ;
        endcase
      end
    end
  end

  task automatic run_pattern(input int m, input string label);
    int exp_count;
    mode = m;
    transactions = (m == Uniform) ? 48 : 2;
    case (m)
      Transpose: active_managers = 16'h7bde;
      Hotspot:   active_managers = ~(16'h1 << (seed % 16));
      default:   active_managers = '1;
    endcase
    rst_ni = 1'b0;
    pattern_done = 1'b0;
    repeat (6) @(negedge clk_i);
    rst_ni = 1'b1;
    cycle = 0;
    while (!pattern_done) begin
      @(posedge clk_i);
      cycle = cycle + 1;
      if (cycle > 12000) $fatal(1, "mesh %s timeout, finished=%h", label, finished);
      if (&finished) begin
        if (overlapped !== active_managers)
          $fatal(1, "unexpected managers with outstanding same-ID reads %h", overlapped);
        for (int s = 0; s < 16; ++s)
          if (cross_destination_pairs[s] != (mode == Uniform ? 8 : 0))
            $fatal(1, "source %0d cross-destination read ordering coverage", s);
        for (int e = 0; e < 20; ++e) begin
          case (mode)
            Uniform:   exp_count = e < 16 ? 45 : 12;
            Transpose: exp_count = e < 16 && e/4 != e%4 ? 2 : 0;
            default:   exp_count = e == int'(seed % 16) ? 30 : 0;
          endcase
          if (writes[e] != exp_count || reads[e] != exp_count)
            $fatal(1, "wrong AXI destination %0d", e);
          for (int orig = 0; orig < 16; ++orig) begin
            logic [1:0] pair;
            pair = touched[e][orig*2 +: 2];
            case (mode)
              Uniform:   if (pair !== ((e<16 && e!=orig || e==16+orig%4) ? 2'b11 : 2'b00))
                $fatal(1, "uniform destination coverage %0d/%0d", orig, e);
              Transpose: if (pair !== (e!=orig && e==4*(orig%4)+orig/4 ? 2'b11 : 2'b00))
                $fatal(1, "transpose destination coverage %0d/%0d", orig, e);
              Hotspot:   if (pair !== (e!=orig && e==int'(seed%16) ? 2'b11 : 2'b00))
                $fatal(1, "hotspot destination coverage %0d/%0d", orig, e);
            endcase
          end
        end
        total_writes = total_writes + ($countones(overlapped) * transactions);
        total_reads  = total_reads  + ($countones(overlapped) * transactions);
        $display("PASS %s %0d managers %0d AXI writes %0d ordered AXI reads, seed=%0d cycles=%0d",
          label, $countones(overlapped), $countones(overlapped)*transactions,
          $countones(overlapped)*transactions, seed, cycle);
        pattern_done = 1'b1;
      end
    end
  endtask

  initial begin
    total_writes = 0;
    total_reads = 0;
    run_pattern(Uniform, "uniform");
    run_pattern(Transpose, "transpose");
    run_pattern(Hotspot, "hotspot");
    if (total_writes != 822 || total_reads != 822)
      $fatal(1, "unexpected total AXI counts %0d/%0d", total_writes, total_reads);
    @(negedge clk_i);
    $display("PASS FlooNoC mesh completed 822 AXI writes and 822 ordered AXI reads");
    $display("FC_DURATION_PS=%0d", $time);
    $finish;
  end
endmodule
"""


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    seed = int(os.environ["FC_SEED"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    with tempfile.TemporaryDirectory(prefix="fc-floo-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        traffic_src = (kit_root / "workload/traffic.sv").read_text()
        tb_marker = "\nmodule tb;"
        if tb_marker not in traffic_src:
            raise RuntimeError("missing 'module tb;' delimiter in workload/traffic.sv")
        mesh_target = work / "mesh_target.sv"
        mesh_target.write_text(traffic_src[: traffic_src.index(tb_marker)] + "\n")
        tb = work / "tb.sv"
        tb.write_text(_render_tb(period_ps, seed, trace_path))
        mdir = work / "obj"
        subprocess.run(
            [
                "sh",
                "-c",
                'ulimit -s unlimited 2>/dev/null || ulimit -s 65520 2>/dev/null || true; exec "$@"',
                "sh",
                "verilator",
                "--binary",
                "--timing",
                "--trace", "--trace-underscore",
                "-fno-var-split",
                "--timescale",
                "1ps/1ps",
                "-j",
                "4",
                "-Wno-fatal",
                "-DSYNTHESIS",
                *(f"-I{kit_root / inc}" for inc in INCLUDES),
                "--Mdir",
                str(mdir),
                "--top-module",
                "tb",
                *(str(kit_root / pkg) for pkg in PACKAGES),
                str(cells),
                str(netlist),
                str(mesh_target),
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
        marker = "PASS FlooNoC mesh completed 822 AXI writes and 822 ordered AXI reads"
        if proc.returncode != 0 or marker not in out:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"floo-axi-mesh scoreboard failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from floo-axi-mesh simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 822,
                "writes": 822,
                "reads": 822,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
