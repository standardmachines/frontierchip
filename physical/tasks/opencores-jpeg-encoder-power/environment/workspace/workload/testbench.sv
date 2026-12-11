// Replay the sample with its table, block strobe, and valid output protocol.
`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 0, ena = 1, dstrb = 0;
  reg [7:0] din = 0;
  wire [5:0] qnt_cnt;
  wire [3:0] size, rlen;
  wire [11:0] amp;
  wire douten;
  reg [7:0] qnt[0:63], pixels[0:`PIXELS-1];
  wire [7:0] qnt_val = qnt[qnt_cnt];
  jpeg_encoder dut(.*);
  always #5 clk = ~clk;
  always @(negedge clk) if (rst && douten === 1'b1) $display("TOKEN %01h %01h %03h", rlen, size, amp);
  integer i, j;
  initial begin
    $readmemh("table.hex", qnt);
    $readmemh("pixels.hex", pixels);
    repeat (8) @(negedge clk);
    rst = 1;
    for (i=0; i<`PIXELS; i=i+64) begin
      dstrb = 1;
      @(negedge clk);
      dstrb = 0;
      for (j=0; j<64; j=j+1) begin
        din = pixels[i+j];
        @(negedge clk);
      end
    end
    din = 0;
    repeat (402) @(negedge clk);
    $finish;
  end
endmodule
