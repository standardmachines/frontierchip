// SPDX-License-Identifier: Apache-2.0
// Boot the four harts on a byte-addressed AXI memory and collect the program's MMIO.
`timescale 1ps/1ps
module matrix_tb;
  import mempool_pkg::*;
  bit clk_i, rst_ni;
  axi_tile_req_t req;
  axi_tile_resp_t resp;
  always #1500 clk_i = !clk_i;

  mempool_group dut (
    .clk_i, .rst_ni, .testmode_i(1'b0), .scan_enable_i(1'b0), .scan_data_i(1'b0),
    .group_id_i('0), .wake_up_i('1), .axi_mst_req_o(req), .axi_mst_resp_i(resp),
    .tcdm_slave_north_req_i('0), .tcdm_slave_north_req_valid_i(1'b0),
    .tcdm_slave_north_resp_ready_i(1'b1), .tcdm_master_north_req_ready_i(1'b0),
    .tcdm_master_north_resp_i('0), .tcdm_master_north_resp_valid_i(1'b0),
    .tcdm_slave_northeast_req_i('0), .tcdm_slave_northeast_req_valid_i(1'b0),
    .tcdm_slave_northeast_resp_ready_i(1'b1), .tcdm_master_northeast_req_ready_i(1'b0),
    .tcdm_master_northeast_resp_i('0), .tcdm_master_northeast_resp_valid_i(1'b0),
    .tcdm_slave_east_req_i('0), .tcdm_slave_east_req_valid_i(1'b0),
    .tcdm_slave_east_resp_ready_i(1'b1), .tcdm_master_east_req_ready_i(1'b0),
    .tcdm_master_east_resp_i('0), .tcdm_master_east_resp_valid_i(1'b0),
    .tcdm_slave_bypass_req_i('0), .tcdm_slave_bypass_req_valid_i(1'b0),
    .tcdm_slave_bypass_resp_ready_i(1'b1), .tcdm_master_bypass_req_ready_i(1'b0),
    .tcdm_master_bypass_resp_i('0), .tcdm_master_bypass_resp_valid_i(1'b0)
  );

  localparam int RAM_BYTES = 131072;
  localparam int CONSOLE = 'h10000000, EXIT_CODE = 'h10000008;
  byte unsigned ram [RAM_BYTES];
  bit reading, writing, write_reply;
  axi_tile_id_t read_id, write_id;
  logic [31:0] read_addr, write_addr;
  logic [7:0] read_left;
  logic [2:0] read_size;
  logic [1:0] read_burst;
  string console_text = "";

  initial begin
    string program_file;
    int fd, length;
    if (!$value$plusargs("program=%s", program_file)) $fatal(1, "missing program");
    fd = $fopen(program_file, "rb");
    if (fd == 0) $fatal(1, "cannot open tile program");
    length = $fread(ram, fd, 'h1000, RAM_BYTES - 'h1000);
    $fclose(fd);
    if (length <= 0) $fatal(1, "empty tile program");
    repeat (8) @(negedge clk_i);
    rst_ni = 1;
    repeat (100000) @(posedge clk_i);
    $fatal(1, "matrix did not report completion");
  end

  always_comb begin
    resp = '0;
    resp.ar_ready = !reading;
    resp.aw_ready = !writing && !write_reply;
    resp.w_ready = writing;
    resp.b_valid = write_reply;
    resp.b.id = write_id;
    resp.r_valid = reading;
    resp.r.id = read_id;
    resp.r.last = read_left == 0;
    if (reading && read_addr < RAM_BYTES) begin
      for (int lane = 0; lane < 16; lane++)
        resp.r.data[8*lane +: 8] = ram[(read_addr & ~32'd15) + lane];
    end
  end

  always @(posedge clk_i) begin
    if (rst_ni) begin
      if (req.ar_valid && resp.ar_ready) begin
        if (req.ar.addr >= RAM_BYTES || req.ar.size > 4 ||
            (req.ar.burst != 0 && req.ar.burst != 1))
          $fatal(1, "unexpected read at %x", req.ar.addr);
        reading <= 1;
        read_id <= req.ar.id;
        read_addr <= req.ar.addr;
        read_left <= req.ar.len;
        read_size <= req.ar.size;
        read_burst <= req.ar.burst;
      end
      if (resp.r_valid && req.r_ready) begin
        if (read_left == 0) reading <= 0;
        else begin
          read_left <= read_left - 1;
          if (read_burst == 1) read_addr <= read_addr + (1 << read_size);
        end
      end
      if (req.aw_valid && resp.aw_ready) begin
        if (req.aw.len != 0) $fatal(1, "unexpected write burst");
        writing <= 1;
        write_id <= req.aw.id;
        write_addr <= req.aw.addr;
      end
      if (req.w_valid && resp.w_ready) begin
        if (!req.w.last) $fatal(1, "missing final write beat");
        writing <= 0;
        write_reply <= 1;
        if (write_addr < RAM_BYTES) begin
          for (int lane = 0; lane < 16; lane++)
            if (req.w.strb[lane]) ram[(write_addr & ~32'd15) + lane] <= req.w.data[8*lane +: 8];
        end else if (write_addr == CONSOLE) begin
          if (!req.w.strb[0]) $fatal(1, "invalid console write strobe");
          console_text = {console_text, req.w.data[7:0]};
        end else if (write_addr == EXIT_CODE) begin
          if (req.w.strb[11:8] != 4'b1111 || req.w.data[95:64] != 0)
            $fatal(1, "program reported failure");
          $write("matrix stdout %s", console_text);
          $display("four-core matrix exited 0");
          $finish;
        end else $fatal(1, "unexpected write at %x", write_addr);
      end
      if (resp.b_valid && req.b_ready) write_reply <= 0;
    end
  end
endmodule
