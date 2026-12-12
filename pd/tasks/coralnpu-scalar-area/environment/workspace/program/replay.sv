// Load code through AXI, release the documented PC and reset CSRs, wait for
// the hardware halt, and read back every byte including the strided guard lanes.
`timescale 1ps/1ps
module tb;
  reg clock = 0, reset_n = 1;
  reg aw_valid = 0, w_valid = 0, b_ready = 0, ar_valid = 0, r_ready = 0;
  reg [31:0] aw_addr, ar_addr;
  reg [2:0] aw_size;
  reg [15:0] w_strb;
  reg [127:0] w_data;
  wire aw_ready, w_ready, b_valid, ar_ready, r_valid, r_last, halted, fault;
  wire [5:0] b_id, r_id;
  wire [1:0] b_resp, r_resp;
  wire [127:0] r_data;
  CoreMiniAxi dut (
    .io_aclk(clock), .io_aresetn(reset_n), .io_irq(1'b0), .io_te(1'b0),
    .io_axi_slave_write_addr_valid(aw_valid), .io_axi_slave_write_addr_ready(aw_ready),
    .io_axi_slave_write_addr_bits_addr(aw_addr), .io_axi_slave_write_addr_bits_id(6'd7),
    .io_axi_slave_write_addr_bits_size(aw_size), .io_axi_slave_write_addr_bits_len(8'd0),
    .io_axi_slave_write_addr_bits_burst(2'b01), .io_axi_slave_write_addr_bits_prot(3'd0),
    .io_axi_slave_write_addr_bits_lock(1'b0), .io_axi_slave_write_addr_bits_cache(4'd0),
    .io_axi_slave_write_addr_bits_qos(4'd0), .io_axi_slave_write_addr_bits_region(4'd0),
    .io_axi_slave_write_data_valid(w_valid), .io_axi_slave_write_data_ready(w_ready),
    .io_axi_slave_write_data_bits_data(w_data), .io_axi_slave_write_data_bits_strb(w_strb),
    .io_axi_slave_write_data_bits_last(1'b1), .io_axi_slave_write_resp_ready(b_ready),
    .io_axi_slave_write_resp_valid(b_valid), .io_axi_slave_write_resp_bits_id(b_id),
    .io_axi_slave_write_resp_bits_resp(b_resp),
    .io_axi_slave_read_addr_valid(ar_valid), .io_axi_slave_read_addr_ready(ar_ready),
    .io_axi_slave_read_addr_bits_addr(ar_addr), .io_axi_slave_read_addr_bits_id(6'd9),
    .io_axi_slave_read_addr_bits_len(8'd0), .io_axi_slave_read_addr_bits_size(3'd4),
    .io_axi_slave_read_addr_bits_burst(2'b01), .io_axi_slave_read_addr_bits_prot(3'd0),
    .io_axi_slave_read_addr_bits_lock(1'b0), .io_axi_slave_read_addr_bits_cache(4'd0),
    .io_axi_slave_read_addr_bits_qos(4'd0), .io_axi_slave_read_addr_bits_region(4'd0),
    .io_axi_slave_read_data_ready(r_ready), .io_axi_slave_read_data_valid(r_valid),
    .io_axi_slave_read_data_bits_data(r_data), .io_axi_slave_read_data_bits_id(r_id),
    .io_axi_slave_read_data_bits_resp(r_resp), .io_axi_slave_read_data_bits_last(r_last),
    .io_axi_master_write_addr_ready(1'b0), .io_axi_master_write_data_ready(1'b0),
    .io_axi_master_write_resp_valid(1'b0), .io_axi_master_write_resp_bits_id('0),
    .io_axi_master_write_resp_bits_resp('0), .io_axi_master_read_addr_ready(1'b0),
    .io_axi_master_read_data_valid(1'b0), .io_axi_master_read_data_bits_data('0),
    .io_axi_master_read_data_bits_id('0), .io_axi_master_read_data_bits_resp('0),
    .io_axi_master_read_data_bits_last(1'b0), .io_halted(halted), .io_fault(fault)
  );

  integer period_ps, total_cycles = 0;
  localparam integer DATA_BEATS = 50;
  reg [127:0] itcm [0:511], initial_dtcm [0:DATA_BEATS-1], expected [0:DATA_BEATS-1];
  reg [127:0] received;

  task automatic reject(input string reason);
    integer fd;
    fd = $fopen("completion.json", "w");
    if (!fd) $fatal(1, "cannot report DUT result");
    $fwrite(fd, "{\"status\":\"fail\",\"reason\":\"%s\"}\n", reason);
    $fclose(fd);
    $fatal(1, "%s", reason);
  endtask

  task automatic tick;
    #(period_ps/2 - ($time % period_ps)) clock = 1;
    #(period_ps-period_ps/2) clock = 0;
    total_cycles++;
    if (total_cycles > 10000) reject("DUT or AXI timed out");
  endtask

  task automatic write_beat(input [31:0] address, input [2:0] size,
                            input [15:0] strobe, input [127:0] data);
    bit take_address, take_data;
    aw_addr = address; aw_size = size; w_data = data; w_strb = strobe;
    aw_valid = 1; w_valid = 1;
    while (aw_valid || w_valid) begin
      #1;
      take_address = aw_valid && aw_ready;
      take_data = w_valid && w_ready;
      tick();
      if (take_address) aw_valid = 0;
      if (take_data) w_valid = 0;
    end
    b_ready = 1;
    #1;
    while (!b_valid) begin tick(); #1; end
    if (b_id !== 6'd7 || b_resp !== 2'b00) reject("AXI write response mismatch");
    tick();
    b_ready = 0;
  endtask

  task automatic read_beat(input [31:0] address, output [127:0] data);
    ar_addr = address; ar_valid = 1;
    #1;
    while (!ar_ready) begin tick(); #1; end
    tick();
    ar_valid = 0; r_ready = 1;
    #1;
    while (!r_valid) begin tick(); #1; end
    if (r_id !== 6'd9 || r_resp !== 2'b00 || r_last !== 1'b1)
      reject("AXI read response mismatch");
    data = r_data;
    tick();
    r_ready = 0;
  endtask

  initial begin
    integer count, fd, kernel_start, kernel_cycles;
    string input_file;
    if (!$value$plusargs("itcm_beats=%d", count) || count < 1 || count > 512)
      $fatal(1, "bad ITCM beat count");
    if (!$value$plusargs("period_ps=%d", period_ps)) period_ps = 2000;
    if (period_ps < 8) $fatal(1, "invalid clock period");
    if (!$value$plusargs("firmware=%s", input_file)) $fatal(1, "missing firmware");
    $readmemh(input_file, itcm, 0, count-1);
    if (!$value$plusargs("initial=%s", input_file)) $fatal(1, "missing initial DTCM");
    $readmemh(input_file, initial_dtcm);
    if (!$value$plusargs("expected=%s", input_file)) $fatal(1, "missing DTCM answers");
    $readmemh(input_file, expected);
    tick(); reset_n = 0; repeat (4) tick(); reset_n = 1; repeat (4) tick();
    for (integer i=0; i<count; i++) write_beat(i*16, 4, '1, itcm[i]);
    for (integer i=0; i<DATA_BEATS; i++) write_beat(32'h10000+i*16, 4, '1, initial_dtcm[i]);
    write_beat(32'h30004, 2, 16'h00f0, '0);
    write_beat(32'h30000, 2, 16'h000f, 128'd1);
    write_beat(32'h30000, 2, 16'h000f, 128'd0);
    kernel_start = total_cycles;
    while (!halted) tick();
    kernel_cycles = total_cycles - kernel_start;
    if (halted !== 1'b1 || fault !== 1'b0 || kernel_cycles < 6)
      reject("processor fault or premature halt");
    for (integer i=0; i<DATA_BEATS; i++) begin
      read_beat(32'h10000+i*16, received);
      if (received !== expected[i])
        reject($sformatf("DTCM beat %0d expected %032h observed %032h", i, expected[i], received));
    end
    fd = $fopen("completion.json", "w");
    if (!fd) $fatal(1, "cannot report DUT result");
    $fwrite(fd, "{\"status\":\"pass\",\"unit\":\"element\",\"units\":42,\"bytes_checked\":800,\"kernel_cycles\":%0d}\n", kernel_cycles);
    $fclose(fd);
    $display("CoralNPU FP32 dot and strided kernels halted after %0d cycles; all 800 DTCM bytes match", kernel_cycles);
    $finish;
  end
endmodule
