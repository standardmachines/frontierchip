// Behavioral source: bespoke-silicon-group/bsg_fakeram a2c856eacdeda5a97e23891378ba34792a3acd3c
// Copyright (c) 2019 Bespoke Silicon Group. See licenses/BSG-FakeRAM.LICENSE.
module bsg_bc05_memory
(
   rd_out,
   addr_in,
   we_in,
   wd_in,
   w_mask_in,
   clk,
   ce_in
);
   parameter BITS = 1;
   parameter WORD_DEPTH = 2;
   parameter ADDR_WIDTH = 1;
   parameter corrupt_mem_on_X_p = 1;

   output reg [BITS-1:0]    rd_out;
   input  [ADDR_WIDTH-1:0]  addr_in;
   input                    we_in;
   input  [BITS-1:0]        wd_in;
   input  [BITS-1:0]        w_mask_in;
   input                    clk;
   input                    ce_in;

   reg    [BITS-1:0]        mem [0:WORD_DEPTH-1];

   integer j;

   always @(posedge clk)
   begin
      if (ce_in)
      begin
         //if ((we_in !== 1'b1 && we_in !== 1'b0) && corrupt_mem_on_X_p)
         if (corrupt_mem_on_X_p &&
             ((^we_in === 1'bx) || (^addr_in === 1'bx))
            )
         begin
            // WEN or ADDR is unknown, so corrupt entire array (using unsynthesizeable for loop)
            for (j = 0; j < WORD_DEPTH; j = j + 1)
               mem[j] <= 'x;
            $display("warning: ce_in=1, we_in is %b, addr_in = %x in fakeram_d64_w8", we_in, addr_in);
         end
         else if (we_in)
         begin
            mem[addr_in] <= (wd_in & w_mask_in) | (mem[addr_in] & ~w_mask_in);
         end
         // read
         rd_out <= mem[addr_in];
      end
      else
      begin
         // Make sure read fails if ce_in is low
         rd_out <= 'x;
      end
   end

endmodule

module fakeram7_64x256(output [255:0] rd_out, input [5:0] addr_in, input we_in,
    input [255:0] wd_in, input clk, input ce_in);
  bsg_bc05_memory #(.BITS(256), .WORD_DEPTH(64), .ADDR_WIDTH(6)) bank(
      .clk(clk), .ce_in(ce_in), .we_in(we_in), .addr_in(addr_in),
      .wd_in(wd_in), .w_mask_in({256{1'b1}}), .rd_out(rd_out));
endmodule

module fakeram7_128x64(output [63:0] rd_out, input [6:0] addr_in, input we_in,
    input [63:0] wd_in, input clk, input ce_in);
  bsg_bc05_memory #(.BITS(64), .WORD_DEPTH(128), .ADDR_WIDTH(7)) bank(
      .clk(clk), .ce_in(ce_in), .we_in(we_in), .addr_in(addr_in),
      .wd_in(wd_in), .w_mask_in({64{1'b1}}), .rd_out(rd_out));
endmodule

module fakeram7_64x28(output [27:0] rd_out, input [5:0] addr_in, input we_in,
    input [27:0] wd_in, input clk, input ce_in);
  bsg_bc05_memory #(.BITS(28), .WORD_DEPTH(64), .ADDR_WIDTH(6)) bank(
      .clk(clk), .ce_in(ce_in), .we_in(we_in), .addr_in(addr_in),
      .wd_in(wd_in), .w_mask_in({28{1'b1}}), .rd_out(rd_out));
endmodule

module fakeram7_64x25(output [24:0] rd_out, input [5:0] addr_in, input we_in,
    input [24:0] wd_in, input clk, input ce_in);
  bsg_bc05_memory #(.BITS(25), .WORD_DEPTH(64), .ADDR_WIDTH(6)) bank(
      .clk(clk), .ce_in(ce_in), .we_in(we_in), .addr_in(addr_in),
      .wd_in(wd_in), .w_mask_in({25{1'b1}}), .rd_out(rd_out));
endmodule
