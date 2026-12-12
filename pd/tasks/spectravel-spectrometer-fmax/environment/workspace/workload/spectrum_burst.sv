// Drive the author’s Wishbone register sequence and compare each accepted spectrum word.
`timescale 1ns/1ps
module spectrum_replay;
  reg clk = 0;
  always #25 clk = !clk;
  reg rst = 1, cyc = 0, stb = 0;
  reg [31:0] addr = 0, data = 0;
  reg [37:0] io_in = 0;
  wire [37:0] io_out;
  wire ack;
  supply1 vdd;
  supply0 vss;
  user_project_wrapper dut (
    .wb_clk_i(clk), .wb_rst_i(rst), .wbs_cyc_i(cyc), .wbs_stb_i(stb),
    .wbs_we_i(1'b1), .wbs_sel_i(4'hf), .wbs_adr_i(addr), .wbs_dat_i(data),
    .wbs_ack_o(ack), .wbs_dat_o(), .io_in(io_in), .io_out(io_out), .io_oeb(),
    .la_data_in(128'b0), .la_oen(128'b0), .la_data_out(), .analog_io(),
    .user_clock2(1'b0), .vccd1(vdd), .vccd2(vdd), .vdda1(vdd), .vdda2(vdd),
    .vssd1(vss), .vssd2(vss), .vssa1(vss), .vssa2(vss)
  );

  task automatic wb_write(input [31:0] address, input [31:0] value);
    begin
      @(negedge clk);
      addr = address;
      data = value;
      cyc = 1;
      stb = 1;
      @(negedge clk);
      stb = 0;
      while (ack !== 1'b1) @(negedge clk);
      // The response must also be sampled at the next rising edge.
      @(negedge clk);
      cyc = 0;
    end
  endtask

  localparam integer FRAME_BYTES = 512;
  localparam integer INPUT_BYTES = 5 * FRAME_BYTES;
  reg [7:0] samples [0:FRAME_BYTES-1];
  reg [15:0] golden [0:127];
  integer sent = 0, received = 0;
  reg active = 0;
  reg [7:0] low_byte;
  reg [15:0] word_out;
  initial begin
    $readmemh("workload/input.txt", samples);
    $readmemh("workload/GoldenData.txt", golden);
    repeat (12) @(negedge clk);
    rst = 0;
    `include "configuration.svh"
    @(negedge clk);
    io_in[24] = 1;       // Idle UART input.
    io_in[11] = 1;       // Accept each output byte.
    io_in[9:2] = samples[0];
    io_in[1] = 1;
    active = 1;
  end

  always @(posedge clk) if (active) begin
    if ((^{io_out[0], io_out[12]}) === 1'bx)
      $fatal(1, "unknown stream handshake after %0d inputs and %0d outputs", sent, received);
    if (io_in[1] && io_out[0] === 1'b1) begin
      sent = sent + 1;
      if (sent == INPUT_BYTES)
        io_in[1] <= 0;
      else
        io_in[9:2] <= samples[sent % FRAME_BYTES];
    end
    if (io_out[12] === 1'b1) begin
      if ((^io_out[20:13]) === 1'bx) $fatal(1, "unknown spectrum byte %0d", received);
      if (received % 2 == 0) begin
        low_byte = io_out[20:13];
      end else begin
        word_out = {io_out[20:13], low_byte};
        if (word_out !== golden[received/2]) $fatal(1, "spectrum mismatch at %0d", received/2);
        $display("SPECTRAVEL_WORD %0d %04x", received/2, word_out);
      end
      received = received + 1;
      if (received == 256) begin
        if (sent != INPUT_BYTES) $fatal(1, "incomplete input burst: %0d bytes", sent);
        $display("SPECTRAVEL_COMPLETE 128");
        $finish;
      end
    end
  end
  initial begin
    repeat (30000) @(posedge clk);
    $fatal(1, "spectrum replay timeout after %0d accepted bytes", received);
  end
endmodule
