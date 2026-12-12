// Two neighboring groups write different rows of one TCDM bank, then read each
// other's rows through their own registered return paths. All accesses are full words.
`timescale 1ps/1ps
module tb;
  localparam integer WORDS_PER_PORT = 32;
  reg clk_i = 0, rst_ni = 1;
  integer period_ps, max_cycles, seed;
  integer north_writes = 0, east_writes = 0, north_reads = 0, east_reads = 0;
  integer contended = 0, contended_stalls = 0;
  reg [58:0] north_req = 0, east_req = 0;
  reg north_valid = 0, east_valid = 0;
  reg north_resp_ready = 0, east_resp_ready = 0;
  reg north_pending = 0, east_pending = 0;
  wire north_ready, east_ready, north_resp_valid, east_resp_valid;
  wire [40:0] north_resp, east_resp;
  time start_ps;

  mempool_group dut (
    .clk_i(clk_i), .rst_ni(rst_ni), .testmode_i(1'b0), .scan_enable_i(1'b0),
    .scan_data_i(1'b0), .group_id_i(2'b0), .wake_up_i(4'b0), .axi_mst_resp_i(144'b0),
    .tcdm_slave_north_req_i(north_req), .tcdm_slave_north_req_valid_i(north_valid),
    .tcdm_slave_north_req_ready_o(north_ready), .tcdm_slave_north_resp_o(north_resp),
    .tcdm_slave_north_resp_ready_i(north_resp_ready), .tcdm_slave_north_resp_valid_o(north_resp_valid),
    .tcdm_slave_east_req_i(east_req), .tcdm_slave_east_req_valid_i(east_valid),
    .tcdm_slave_east_req_ready_o(east_ready), .tcdm_slave_east_resp_o(east_resp),
    .tcdm_slave_east_resp_ready_i(east_resp_ready), .tcdm_slave_east_resp_valid_o(east_resp_valid),
    .tcdm_slave_northeast_req_i(59'b0), .tcdm_slave_northeast_req_valid_i(1'b0),
    .tcdm_slave_northeast_resp_ready_i(1'b1), .tcdm_slave_bypass_req_i(59'b0),
    .tcdm_slave_bypass_req_valid_i(1'b0), .tcdm_slave_bypass_resp_ready_i(1'b1),
    .tcdm_master_north_req_ready_i(1'b0), .tcdm_master_north_resp_i(41'b0),
    .tcdm_master_north_resp_valid_i(1'b0), .tcdm_master_east_req_ready_i(1'b0),
    .tcdm_master_east_resp_i(41'b0), .tcdm_master_east_resp_valid_i(1'b0),
    .tcdm_master_northeast_req_ready_i(1'b0), .tcdm_master_northeast_resp_i(41'b0),
    .tcdm_master_northeast_resp_valid_i(1'b0), .tcdm_master_bypass_req_ready_i(1'b0),
    .tcdm_master_bypass_resp_i(41'b0), .tcdm_master_bypass_resp_valid_i(1'b0)
  );

  function automatic [7:0] bank_row(input bit writer, input integer index);
    bank_row = 128 + writer * WORDS_PER_PORT + index;
  endfunction
  function automatic [31:0] word_value(input bit writer, input integer index);
    word_value = (32'h7966a783 * (bank_row(writer, index) + 1)) ^ (32'h9e3779b9 * seed);
  endfunction
  function automatic [8:0] metadata(input bit lane, input integer index);
    // meta_id[2:0], core_id[1:0], and AMO opcode[3:0]. Zero selects an ordinary access.
    metadata = {index[2:0], 1'b0, lane, 4'b0};
  endfunction
  function automatic [58:0] request(input bit lane, input integer index, input bit load);
    reg owner;
    reg [31:0] value;
    begin
      owner = load ? !lane : lane;
      value = load ? 0 : word_value(owner, index);
      // wdata, write enable, four byte enables, row, bank number, return tile.
      request = {metadata(lane, index), value, !load, 4'hf, bank_row(owner, index), 4'd3, 1'b0};
    end
  endfunction
  function automatic [40:0] response(input bit lane, input integer index);
    response = {metadata(lane, index), word_value(!lane, index)};
  endfunction

  task automatic failure(input string reason);
    integer file;
    begin
      file = $fopen("completion.json", "w");
      $fdisplay(file, "{\"status\":\"fail\",\"reason\":\"%0s\"}", reason);
      $fclose(file);
      $fatal(1, "%s", reason);
    end
  endtask

  initial begin
    if (!$value$plusargs("period_ps=%d", period_ps) || period_ps < 2 ||
        !$value$plusargs("seed=%d", seed) || !$value$plusargs("max_cycles=%d", max_cycles)) $fatal;
    forever begin
      #(period_ps / 2) clk_i = 1;
      #(period_ps - period_ps / 2) clk_i = 0;
    end
  end

  integer cycle, log_file;
  reg load;
  initial begin : traffic
    #1 rst_ni = 0;
    repeat (8) @(posedge clk_i);
    @(negedge clk_i);
    rst_ni = 1;
    start_ps = $time;
    if (!$test$plusargs("no_vcd")) begin
      $dumpfile("activity.vcd");
      $dumpvars(0, dut);
    end
    for (cycle = 0; cycle < max_cycles &&
         (north_reads != WORDS_PER_PORT || east_reads != WORDS_PER_PORT); cycle = cycle + 1) begin
      load = north_writes == WORDS_PER_PORT && east_writes == WORDS_PER_PORT;
      north_valid = load ? !north_pending && north_reads < WORDS_PER_PORT : north_writes < WORDS_PER_PORT;
      east_valid = load ? !east_pending && east_reads < WORDS_PER_PORT : east_writes < WORDS_PER_PORT;
      north_req = north_valid ? request(0, load ? north_reads : north_writes, load) : 0;
      east_req = east_valid ? request(1, load ? east_reads : east_writes, load) : 0;
      north_resp_ready = cycle % 5 != 0;
      east_resp_ready = cycle % 7 != 0;
      @(posedge clk_i);
      if (north_valid && east_valid) begin
        contended = contended + 1;
        if (north_ready === 1'b0 || east_ready === 1'b0) contended_stalls = contended_stalls + 1;
      end
      if (north_valid && north_ready) begin
        if (load) north_pending = 1;
        else north_writes = north_writes + 1;
      end
      if (east_valid && east_ready) begin
        if (load) east_pending = 1;
        else east_writes = east_writes + 1;
      end
      if (north_resp_valid && north_resp_ready) begin
        if (!north_pending || north_resp !== response(0, north_reads)) begin
          $display("north read %0d at cycle %0d: got %h, expected %h, pending %0d",
                   north_reads, cycle, north_resp, response(0, north_reads), north_pending);
          failure("north remote response");
        end
        north_pending = 0;
        north_reads = north_reads + 1;
      end
      if (east_resp_valid && east_resp_ready) begin
        if (!east_pending || east_resp !== response(1, east_reads)) begin
          $display("east read %0d at cycle %0d: got %h, expected %h, pending %0d",
                   east_reads, cycle, east_resp, response(1, east_reads), east_pending);
          failure("east remote response");
        end
        east_pending = 0;
        east_reads = east_reads + 1;
      end
      @(negedge clk_i);
    end
    if (north_reads != WORDS_PER_PORT || east_reads != WORDS_PER_PORT) begin
      $display("remote timeout: writes north=%0d east=%0d, reads north=%0d east=%0d, pending=%b%b",
               north_writes, east_writes, north_reads, east_reads, north_pending, east_pending);
      failure("remote completion timeout");
    end else if (!contended_stalls) begin
      failure("no observable bank contention");
    end else begin
      log_file = $fopen("completion.json", "w");
      $fwrite(log_file, "{\"status\":\"pass\",\"units\":%0d,\"duration_ps\":%0d,", north_reads + east_reads, $time - start_ps);
      $fwrite(log_file, "\"north_writes\":%0d,\"east_writes\":%0d,\"north_reads\":%0d,\"east_reads\":%0d,", north_writes, east_writes, north_reads, east_reads);
      $fdisplay(log_file, "\"contended_cycles\":%0d,\"contended_stalls\":%0d}", contended, contended_stalls);
      $fclose(log_file);
      $finish;
    end
  end
endmodule
