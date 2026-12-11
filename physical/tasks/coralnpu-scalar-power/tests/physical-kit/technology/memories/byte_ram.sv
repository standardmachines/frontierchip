// A synchronous 512-byte memory implemented with characterized ASAP7 standard cells.
module CoralByteRam512(
  input wire clock, read_enable, write_enable,
  input wire [8:0] addr,
  input wire [7:0] wdata,
  output wire [7:0] rdata
);
  reg [8:0] last_read;
  reg [7:0] words [0:511];

  always @(posedge clock) begin
    if (read_enable)
      last_read <= addr;
    if (write_enable)
      words[addr] <= wdata;
  end
  // A write to the last read address is visible immediately after that edge.
  assign rdata = words[last_read];
endmodule
