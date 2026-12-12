`timescale 1ps/1ps

// All sixteen managers issue pairs of same-ID reads after initializing both addressed words.
module mesh_distributions;
  import floo_axi_mesh_noc_pkg::*;
  localparam int Uniform = 0, Transpose = 1, Hotspot = 2;
  logic clk_i = 0, rst_ni, test_enable_i = 0;
  axi_in_req_t [3:0][3:0] cluster_axi_in_req_i;
  axi_in_rsp_t [3:0][3:0] cluster_axi_in_rsp_o;
  axi_out_req_t [3:0][3:0] cluster_axi_out_req_o;
  axi_out_rsp_t [3:0][3:0] cluster_axi_out_rsp_i;
  axi_out_req_t [3:0] hbm_axi_out_req_o;
  axi_out_rsp_t [3:0] hbm_axi_out_rsp_i;
  int writes[20], reads[20], cross_destination_pairs[16], cycle, mode, transactions;
  logic [31:0] touched[20];
  logic [15:0] finished, overlapped, active_managers;
  int unsigned seed;
  string pattern;
  bit swap_read_pair, cross_row_hbm;
  floo_axi_mesh_noc dut (.*);
  always #1000 clk_i = ~clk_i;

  function automatic int destination(input int origin, seq);
    case (mode)
      Uniform: begin
        // XY routes west before changing row, and the west edge ejects directly into HBM.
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
    return {32'(seed ^ (32'h4cd3719d * (seq+1))), 32'(origin*8191 + 1237*seq + 42937)};
  endfunction

  initial begin
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    if (!$value$plusargs("pattern=%s", pattern)) $fatal(1,"specify a traffic pattern");
    case (pattern)
      "uniform": mode = Uniform;
      "transpose": mode = Transpose;
      "hotspot": mode = Hotspot;
      default: $fatal(1,"unknown traffic pattern %s",pattern);
    endcase
    swap_read_pair = $test$plusargs("swap_read_pair");
    if (swap_read_pair && mode != Hotspot) $fatal(1,"use hotspot for the read-order control");
    cross_row_hbm = $test$plusargs("cross_row_hbm");
    if (cross_row_hbm && mode != Uniform) $fatal(1,"use uniform for the HBM route control");
    transactions = mode == Uniform ? 48 : 2;
    case (mode)
      Transpose: active_managers = 16'h7bde;
      Hotspot: active_managers = ~(16'h1 << (seed % 16));
      default: active_managers = '1;
    endcase
    rst_ni = 1; #1 rst_ni = 0; repeat (6) @(negedge clk_i); rst_ni = 1;
  end
  for (genvar e=0; e<20; ++e) begin : targets
    wire axi_out_req_t req;
    axi_out_rsp_t rsp;
    if (e < 16) begin
      assign req = cluster_axi_out_req_o[e/4][e%4];
      assign cluster_axi_out_rsp_i[e/4][e%4] = rsp;
    end else begin
      assign req = hbm_axi_out_req_o[e-16];
      assign hbm_axi_out_rsp_i[e-16] = rsp;
    end
    mesh_target #(.Endpoint(e), .WordBits(5)) target (.clk(clk_i), .rst_n(rst_ni), .swap_read_pair(swap_read_pair),
      .req(req), .rsp(rsp), .writes(writes[e]), .reads(reads[e]), .touched(touched[e]));
  end
  for (genvar origin=0; origin<16; ++origin) begin : managers
    axi_in_req_t req;
    wire axi_in_rsp_t rsp = cluster_axi_in_rsp_o[origin/4][origin%4];
    assign cluster_axi_in_req_i[origin/4][origin%4] = req;
    enum logic [1:0] {Write, WriteResp, ReadPair, Done} state;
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
      // Eventual RREADY prevents an artificially serialized subordinate from deadlocking.
      req.r_ready = state == ReadPair && (issued == 2 || read_age > 24) && (cycle+origin)%4 != 0;
    end
    always_ff @(posedge clk_i) begin
      if (!rst_ni) begin
        // NoLoopback excludes any manager targeting its own cluster.
        state <= active_managers[origin] ? Write : Done; pair_base <= 0; write_pos <= 0; aw_done <= 0; w_done <= 0;
        issued <= 0; received <= 0; read_age <= 0; finished[origin] <= !active_managers[origin]; overlapped[origin] <= 0;
        cross_destination_pairs[origin] <= 0;
      end else begin
        case (state)
          Write: begin
            if (req.aw_valid && rsp.aw_ready) aw_done <= 1;
            if (req.w_valid && rsp.w_ready) w_done <= 1;
            if ((aw_done || rsp.aw_ready) && (w_done || rsp.w_ready)) state <= WriteResp;
          end
          WriteResp: if (req.b_ready && rsp.b_valid) begin
            if (rsp.b.id !== id || rsp.b.resp !== 0) $fatal(1,"source %0d bad B",origin);
            aw_done <= 0; w_done <= 0;
            if (write_pos == 0) begin write_pos <= 1; state <= Write; end
            else begin state <= ReadPair; issued <= 0; received <= 0; read_age <= 0; end
          end
          ReadPair: begin
            if (issued > 0) read_age <= read_age+1;
            if (req.ar_valid && rsp.ar_ready) begin
              issued <= issued+1;
              if (issued == 1 && received == 0 && !(req.r_ready && rsp.r_valid)) overlapped[origin] <= 1;
            end
            if (req.r_ready && rsp.r_valid) begin
              if (received >= issued || rsp.r.id !== id || rsp.r.resp !== 0 || !rsp.r.last ||
                  rsp.r.data !== payload(origin, pair_base+received))
                $fatal(1,"source %0d bad ordered R at sequence %0d",origin,pair_base+received);
              received <= received+1;
              if (received == 1) begin
                if (destination(origin,pair_base) != destination(origin,pair_base+1))
                  cross_destination_pairs[origin] <= cross_destination_pairs[origin]+1;
                if (pair_base+2 == transactions) begin finished[origin] <= 1; state <= Done; end
                else begin pair_base <= pair_base+2; write_pos <= 0; state <= Write; end
              end
            end
          end
          Done: ;
        endcase
      end
    end
  end
  always_ff @(posedge clk_i) begin
    if (!rst_ni) cycle <= 0;
    else begin
      cycle <= cycle+1;
      if (cycle > 12000) $fatal(1,"mesh %s timeout, finished=%h",pattern,finished);
      if (&finished) begin
        if (overlapped !== active_managers)
          $fatal(1,"unexpected managers with outstanding same-ID reads %h",overlapped);
        for (int s=0; s<16; ++s)
          if (cross_destination_pairs[s] != (mode == Uniform ? 8 : 0))
            $fatal(1,"source %0d cross-destination read ordering coverage",s);
        for (int e=0; e<20; ++e) begin
          int expected;
          case (mode)
            Uniform: expected = e<16 ? 45 : 12;
            Transpose: expected = e<16 && e/4 != e%4 ? 2 : 0;
            default: expected = e==int'(seed%16) ? 30 : 0;
          endcase
          if (writes[e] != expected || reads[e] != expected) $fatal(1,"wrong AXI destination %0d",e);
          for (int origin=0; origin<16; ++origin) begin
            logic [1:0] pair;
            pair = touched[e][origin*2+:2];
            case (mode)
              Uniform: if (pair !== ((e<16 && e!=origin || e==16+origin%4) ? 2'b11 : 2'b00))
                $fatal(1,"uniform destination coverage %0d/%0d",origin,e);
              Transpose: if (pair !== (e!=origin && e==4*(origin%4)+origin/4 ? 2'b11 : 2'b00))
                $fatal(1,"transpose destination coverage %0d/%0d",origin,e);
              Hotspot: if (pair !== (e!=origin && e==int'(seed%16) ? 2'b11 : 2'b00))
                $fatal(1,"hotspot destination coverage %0d/%0d",origin,e);
            endcase
          end
        end
        $display("PASS %s %0d managers %0d AXI writes %0d ordered AXI reads, seed=%0d cycles=%0d",
          pattern,$countones(overlapped),$countones(overlapped)*transactions,
          $countones(overlapped)*transactions,seed,cycle);
        $finish;
      end
    end
  end
endmodule
