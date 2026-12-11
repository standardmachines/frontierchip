`timescale 1ps/1ps

// A single-outstanding AXI subordinate with independent AW, W, AR and response stalls.
module mesh_target
  import floo_axi_mesh_noc_pkg::*;
#(parameter int Endpoint = 0, WordBits = 4) (
  input logic clk, rst_n, swap_read_pair,
  input axi_out_req_t req,
  output axi_out_rsp_t rsp,
  output int writes, reads,
  output logic [(1<<WordBits)-1:0] touched
);
  logic [63:0] words[1<<WordBits];
  logic have_aw, have_w, b_valid, r_valid;
  logic [WordBits-1:0] write_index;
  axi_out_id_t write_id, read_id;
  logic [63:0] write_data, read_data;
  int cycle;
  localparam logic [31:0] Region = Endpoint < 16 ? Endpoint : 'h8000 + Endpoint-16;
  always_comb begin
    rsp = '0;
    rsp.aw_ready = !have_aw && !b_valid && (cycle + Endpoint) % 4 != 0;
    rsp.w_ready = !have_w && !b_valid && (cycle + Endpoint) % 3 != 0;
    rsp.ar_ready = !r_valid && (cycle + Endpoint) % 5 != 0;
    rsp.b_valid = b_valid;
    rsp.b.id = write_id;
    rsp.r_valid = r_valid;
    rsp.r.id = read_id;
    rsp.r.data = read_data;
    rsp.r.last = 1'b1;
  end
  always_ff @(posedge clk) begin
    if (!rst_n) begin
      cycle <= 0; have_aw <= 0; have_w <= 0; b_valid <= 0; r_valid <= 0;
      writes <= 0; reads <= 0; touched <= '0;
    end else begin
      cycle <= cycle + 1;
      if (req.aw_valid && rsp.aw_ready) begin
        if (req.aw.len != 0 || req.aw.size != 3 || req.aw.addr[2:0] != 0 || req.aw.addr[15:WordBits+3] != 0 || req.aw.addr[47:16] !== Region)
          $fatal(1, "target %0d received malformed AW addr=%h len=%0d size=%0d expected_region=%h",
            Endpoint, req.aw.addr, req.aw.len, req.aw.size, Region);
        have_aw <= 1; write_id <= req.aw.id; write_index <= req.aw.addr[WordBits+2:3];
      end
      if (req.w_valid && rsp.w_ready) begin
        if (!req.w.last || req.w.strb != '1) $fatal(1, "target %0d received malformed W", Endpoint);
        have_w <= 1; write_data <= req.w.data;
      end
      if (have_aw && have_w) begin
        words[write_index] <= write_data; touched[write_index] <= 1;
        have_aw <= 0; have_w <= 0; b_valid <= 1; writes <= writes + 1;
      end
      if (b_valid && req.b_ready) b_valid <= 0;
      if (req.ar_valid && rsp.ar_ready) begin
        if (req.ar.len != 0 || req.ar.size != 3 || req.ar.addr[2:0] != 0 || req.ar.addr[15:WordBits+3] != 0 || req.ar.addr[47:16] !== Region || !touched[req.ar.addr[WordBits+2:3]])
          $fatal(1, "target %0d received unexpected AR %h", Endpoint, req.ar.addr);
        read_id <= req.ar.id;
        read_data <= words[req.ar.addr[WordBits+2:3] ^ WordBits'(swap_read_pair)];
        r_valid <= 1; reads <= reads + 1;
      end
      if (r_valid && req.r_ready) r_valid <= 0;
    end
  end
endmodule

module tb;
  import floo_axi_mesh_noc_pkg::*;
  logic clk_i = 0, rst_ni, test_enable_i = 0;
  axi_in_req_t [3:0][3:0] cluster_axi_in_req_i;
  axi_in_rsp_t [3:0][3:0] cluster_axi_in_rsp_o;
  axi_out_req_t [3:0][3:0] cluster_axi_out_req_o;
  axi_out_rsp_t [3:0][3:0] cluster_axi_out_rsp_i;
  axi_out_req_t [3:0] hbm_axi_out_req_o;
  axi_out_rsp_t [3:0] hbm_axi_out_rsp_i;
  int writes[20], reads[20], seed, cycle;
  logic [15:0] finished;
  floo_axi_mesh_noc dut (.*);
  always #1000 clk_i = ~clk_i;
  initial begin
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    rst_ni = 1; #1 rst_ni = 0; repeat (6) @(negedge clk_i); rst_ni = 1;
  end
  for (genvar h = 0; h < 4; ++h) begin : gen_hbm
    mesh_target #(.Endpoint(16+h)) target (.clk(clk_i), .rst_n(rst_ni), .swap_read_pair(1'b0),
      .req(hbm_axi_out_req_o[h]), .rsp(hbm_axi_out_rsp_i[h]), .writes(writes[16+h]), .reads(reads[16+h]), .touched());
  end
  for (genvar x = 0; x < 4; ++x) begin : gen_x
    for (genvar y = 0; y < 4; ++y) begin : gen_y
      localparam int Origin = 4*x+y;
      localparam int Opposite = 15-Origin;
      mesh_target #(.Endpoint(Origin)) target (.clk(clk_i), .rst_n(rst_ni), .swap_read_pair(1'b0),
        .req(cluster_axi_out_req_o[x][y]), .rsp(cluster_axi_out_rsp_i[x][y]), .writes(writes[Origin]), .reads(reads[Origin]), .touched());
      axi_in_req_t req;
      wire axi_in_rsp_t rsp = cluster_axi_in_rsp_o[x][y];
      assign cluster_axi_in_req_i[x][y] = req;
      enum logic [2:0] {Write, WriteResp, Read, ReadResp, Done} state;
      logic peer, aw_done, w_done;
      logic [47:0] address;
      logic [63:0] data;
      axi_in_id_t id;
      always_comb begin
        address = (peer ? (48'(Opposite)<<16) : (48'h80000000 + (48'(y)<<16))) + 8*Origin;
        data = {32'(seed ^ (peer ? 32'hab4786e3 : 32'h91feeb10)), 32'(Origin * 8191 + 42937)};
        id = 4'(Origin ^ seed ^ (peer ? 9 : 2));
        req = '0;
        req.aw_valid = (state == Write) && !aw_done;
        req.aw.addr = address; req.aw.id = id; req.aw.size = 3; req.aw.burst = 1;
        req.w_valid = (state == Write) && !w_done;
        req.w.data = data; req.w.strb = '1; req.w.last = 1;
        req.b_ready = (state == WriteResp) && (cycle+Origin)%3 != 0;
        req.ar_valid = (state == Read);
        req.ar.addr = address; req.ar.id = id; req.ar.size = 3; req.ar.burst = 1;
        req.r_ready = (state == ReadResp) && (cycle+Origin)%4 != 0;
      end
      always_ff @(posedge clk_i) begin
        if (!rst_ni) begin
          state <= Write; peer <= 0; aw_done <= 0; w_done <= 0; finished[Origin] <= 0;
        end else begin
          case (state)
            Write: begin
              if (req.aw_valid && rsp.aw_ready) aw_done <= 1;
              if (req.w_valid && rsp.w_ready) w_done <= 1;
              if ((aw_done || rsp.aw_ready) && (w_done || rsp.w_ready)) state <= WriteResp;
            end
            WriteResp: if (req.b_ready && rsp.b_valid) begin
              if (rsp.b.id !== id || rsp.b.resp !== 0) $fatal(1, "source %0d bad B", Origin);
              state <= Read;
            end
            Read: if (req.ar_valid && rsp.ar_ready) state <= ReadResp;
            ReadResp: if (req.r_ready && rsp.r_valid) begin
              if (rsp.r.id !== id || rsp.r.resp !== 0 || !rsp.r.last || rsp.r.data !== data)
                $fatal(1, "source %0d wrong read data/ID/status for %h", Origin, address);
              if (peer) begin finished[Origin] <= 1; state <= Done; end
              else begin peer <= 1; aw_done <= 0; w_done <= 0; state <= Write; end
            end
            Done: ;
          endcase
        end
      end
    end
  end
  always_ff @(posedge clk_i) begin
    if (!rst_ni) cycle <= 0;
    else begin
      cycle <= cycle + 1;
      if (cycle > 2000) $fatal(1, "mesh timeout, finished=%h", finished);
      if (&finished) begin
        for (int t=0; t<20; ++t)
          if (writes[t] != (t<16 ? 1 : 4) || reads[t] != writes[t])
            $fatal(1, "target %0d transaction count mismatch: writes=%0d reads=%0d", t, writes[t], reads[t]);
        $display("PASS 16 managers 20 targets 32 AXI writes 32 verified AXI reads, seed=%0d cycles=%0d", seed, cycle);
        $finish;
      end
    end
  end
endmodule
