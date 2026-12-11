// A fetch-only AXI ROM and a checked, noncacheable write sink for the RV32 example.
module mf10_example;
  timeunit 1ns;
  timeprecision 1ps;
  bit clk, rst_l;
  parameter realtime CORE_PERIOD_NS = 2.0;
  always #(CORE_PERIOD_NS/2.0) clk = !clk;

  logic [2:0] fetch_id, response_id, retired;
  logic [31:0] fetch_address, read_address, burst_start;
  logic [7:0] fetch_length, beats_left, burst_length;
  logic [2:0] fetch_size;
  logic [1:0] fetch_burst, burst_type;
  logic fetch_valid, read_valid, read_ready;
  logic store_address_valid, store_data_valid, store_last, store_response_ready;
  logic [31:0] store_address, accepted_address;
  logic [3:0] store_id, accepted_id;
  logic [2:0] store_size;
  logic [7:0] store_length, strobes;
  logic [63:0] store_data, rom[0:511];
  logic address_received, response_pending, unexpected_read, unexpected_fetch_write;
  int received, retirements;
  string image;

  swerv_wrapper dut (
    .clk, .rst_l, .rst_vec('0), .nmi_vec('0), .extintsrc_req('0), .nmi_int(1'b0), .timer_int(1'b0),
    .lsu_bus_clk_en(1'b1), .ifu_bus_clk_en(1'b1), .dbg_bus_clk_en(1'b1), .dma_bus_clk_en(1'b1),
    .mpc_reset_run_req(1'b1), .mpc_debug_run_req(1'b0), .mpc_debug_halt_req(1'b0),
    .i_cpu_run_req(1'b0), .i_cpu_halt_req(1'b0), .jtag_tck(1'b0), .jtag_tms(1'b0),
    .jtag_tdi(1'b0), .jtag_trst_n(1'b0), .jtag_id('0), .mbist_mode(1'b0), .scan_mode(1'b0),
    .trace_rv_i_valid_ip(retired), .ifu_axi_arvalid(fetch_valid), .ifu_axi_araddr(fetch_address),
    .ifu_axi_arid(fetch_id), .ifu_axi_arlen(fetch_length), .ifu_axi_arsize(fetch_size),
    .ifu_axi_arburst(fetch_burst), .ifu_axi_arready(!read_valid), .ifu_axi_rready(read_ready),
    .ifu_axi_rid(response_id), .ifu_axi_rvalid(read_valid), .ifu_axi_rresp('0),
    .ifu_axi_rlast(beats_left == 0), .ifu_axi_rdata(rom[read_address[11:3]]),
    .ifu_axi_awvalid(unexpected_fetch_write), .ifu_axi_awready('0), .ifu_axi_wready('0),
    .ifu_axi_bid('0), .ifu_axi_bvalid('0), .ifu_axi_bresp('0),
    .lsu_axi_arvalid(unexpected_read), .lsu_axi_arready('0), .lsu_axi_rid('0), .lsu_axi_rvalid('0),
    .lsu_axi_rresp('0), .lsu_axi_rdata('0), .lsu_axi_rlast('0), .lsu_axi_awvalid(store_address_valid),
    .lsu_axi_awaddr(store_address), .lsu_axi_awid(store_id), .lsu_axi_awsize(store_size),
    .lsu_axi_awlen(store_length), .lsu_axi_awready(!address_received && !response_pending),
    .lsu_axi_wvalid(store_data_valid), .lsu_axi_wdata(store_data), .lsu_axi_wstrb(strobes),
    .lsu_axi_wlast(store_last), .lsu_axi_wready(address_received), .lsu_axi_bid(accepted_id),
    .lsu_axi_bvalid(response_pending), .lsu_axi_bresp('0), .lsu_axi_bready(store_response_ready),
    .sb_axi_awready('0), .sb_axi_wready('0), .sb_axi_bid('0), .sb_axi_bvalid('0), .sb_axi_bresp('0),
    .sb_axi_arready('0), .sb_axi_rid('0), .sb_axi_rvalid('0), .sb_axi_rresp('0),
    .sb_axi_rdata('0), .sb_axi_rlast('0), .dma_axi_arvalid('0), .dma_axi_awvalid('0),
    .dma_axi_wvalid('0), .dma_axi_wlast('0), .dma_axi_bready('0), .dma_axi_rready('0),
    .dma_axi_awid('0), .dma_axi_awaddr('0), .dma_axi_awsize('0), .dma_axi_awprot('0),
    .dma_axi_awlen('0), .dma_axi_awburst('0), .dma_axi_wdata('0), .dma_axi_wstrb('0),
    .dma_axi_arid('0), .dma_axi_araddr('0), .dma_axi_arsize('0), .dma_axi_arprot('0),
    .dma_axi_arlen('0), .dma_axi_arburst('0)
  );

  initial begin
    if (!$value$plusargs("rom=%s", image)) $fatal(1, "missing +rom");
    $readmemh(image, rom);
    repeat (12) @(negedge clk);
    rst_l = 1;
    bank_traffic::enabled = 1;
    repeat (30000) @(negedge clk);
    $fatal(1, "signature timeout after %0d words and %0d retired instructions", received, retirements);
  end

  always @(posedge clk) if (rst_l) begin
    retirements <= retirements + $countones(retired);
    if (unexpected_read || unexpected_fetch_write) $fatal(1, "unexpected external access");
    if (fetch_valid && !read_valid) begin
      if (fetch_address >= 4096 || fetch_size != 3 || !(fetch_burst inside {1, 2}))
        $fatal(1, "unsupported instruction fetch %h size %d burst %d", fetch_address, fetch_size, fetch_burst);
      read_valid <= 1;
      read_address <= fetch_address;
      response_id <= fetch_id;
      beats_left <= fetch_length;
      burst_length <= fetch_length;
      burst_start <= fetch_address;
      burst_type <= fetch_burst;
    end
    if (read_valid && read_ready) begin
      logic [31:0] mask;
      mask = (32'(burst_length) + 1) * 8 - 1;
      read_address <= burst_type == 2 ? (burst_start & ~mask) | ((read_address + 8) & mask) : read_address + 8;
      if (beats_left == 0) read_valid <= 0;
      else beats_left <= beats_left - 1'b1;
    end
    if (store_address_valid && !address_received && !response_pending) begin
      if (store_length != 0 || store_size != 2) $fatal(1, "expected single word store");
      address_received <= 1;
      accepted_address <= store_address;
      accepted_id <= store_id;
    end
    if (store_data_valid && address_received) begin
      if (!store_last) $fatal(1, "missing last beat");
      case (accepted_address)
        32'hd0580000: begin
          logic [31:0] expected;
          expected = 32'h81c64057 + (63 - received) * 32'h10203041;
          if (received >= 64 || strobes !== 8'h0f || store_data[31:0] !== expected)
            $fatal(1, "word %0d expected %08x observed %08x", received, expected, store_data[31:0]);
          received <= received + 1;
        end
        32'hd0580004: begin
          if (received != 64 || strobes !== 8'hf0 || store_data[63:32] !== 32'h53575256 || retirements == 0)
            $fatal(1, "incomplete checked signature");
          if (bank_traffic::reads[39] != 8 || bank_traffic::writes[39] != 8 ||
              bank_traffic::reads[34] != 16 || bank_traffic::writes[34] == 0 ||
              bank_traffic::reads[21] != 4 || bank_traffic::writes[21] == 0)
            $fatal(1, "missing expected physical SRAM transactions");
          $display("SWERV_DCCM_SIGNATURE_PASS words=64 dccm_read_write_banks=8 icache_data_read_banks=16 icache_tag_read_banks=4");
          $finish;
        end
        default: $fatal(1, "unexpected store %h", accepted_address);
      endcase
      address_received <= 0;
      response_pending <= 1;
    end
    if (response_pending && store_response_ready) response_pending <= 0;
  end
endmodule
