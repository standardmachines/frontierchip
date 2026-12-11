module CoralMaskedTCM #(
  parameter int DEPTH = 512,
  localparam int ADDR_WIDTH = $clog2(DEPTH),
  localparam int BANKS = DEPTH / 512,
  localparam int BANK_WIDTH = BANKS == 1 ? 1 : $clog2(BANKS)
) (
  input wire clock, enable, write,
  input wire [ADDR_WIDTH-1:0] addr,
  input wire [127:0] wdata,
  input wire [15:0] wmask,
  output wire [127:0] rdata
);
  reg [BANK_WIDTH-1:0] read_bank;
  wire [127:0] bank_data [0:BANKS-1];
  genvar bank, lane;
  generate for (bank = 0; bank < BANKS; bank = bank + 1) begin : banks
    wire select_bank = enable && (addr >> 9) == bank;
    for (lane = 0; lane < 16; lane = lane + 1) begin : lanes
      CoralByteRam512 mem(
        .clock(clock),
        .read_enable(select_bank && !write),
        .write_enable(select_bank && write && wmask[lane]),
        .addr(addr[8:0]),
        .wdata(wdata[8*lane +: 8]),
        .rdata(bank_data[bank][8*lane +: 8])
      );
    end
  end endgenerate
  always @(posedge clock)
    if (enable && !write)
      read_bank <= addr >> 9;
  assign rdata = bank_data[read_bank];
endmodule

module Sram_512x128 (
  input wire clock, enable, write,
  input wire [8:0] addr,
  input wire [127:0] wdata,
  input wire [15:0] wmask,
  output wire [127:0] rdata
);
  CoralMaskedTCM #(.DEPTH(512)) storage (.*);
endmodule

module Sram_2048x128 (
  input wire clock, enable, write,
  input wire [10:0] addr,
  input wire [127:0] wdata,
  input wire [15:0] wmask,
  output wire [127:0] rdata
);
  CoralMaskedTCM #(.DEPTH(2048)) storage (.*);
endmodule
