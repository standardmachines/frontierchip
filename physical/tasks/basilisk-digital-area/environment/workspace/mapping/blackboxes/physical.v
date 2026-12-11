(* blackbox *) module sg13g2_inv_1 (Y, A);
output Y;
input A;
endmodule

(* blackbox *) module sg13g2_buf_1 (X, A);
output X;
input A;
endmodule

(* blackbox *) module sg13g2_mux2_1 (X, A0, A1, S);
output X;
input A0, A1, S;
endmodule

(* blackbox *) module sg13g2_slgcp_1 (GCLK, GATE, SCE, CLK);
output GCLK;
input GATE, SCE, CLK;
endmodule

(* blackbox *) module ixc013_i16x (
  inout  logic PAD,
  output logic DOUT
);

endmodule

(* blackbox *) module ixc013_b16m (
  inout  logic PAD,
  input  logic DIN,
  output logic DOUT,
  input  logic OEN
);

endmodule

(* blackbox *) module ixc013_b16mpup (
  inout  logic PAD,
  input  logic DIN,
  output logic DOUT,
  input  logic OEN
);

endmodule

(* blackbox *) module ixc013_b16mpdn (
  inout  logic PAD,
  input  logic DIN,
  output logic DOUT,
  input  logic OEN
);

endmodule

(* blackbox *) module vddcore;

endmodule

(* blackbox *) module gndcore;

endmodule

(* blackbox *) module vddpad;

endmodule

(* blackbox *) module gndpad;

endmodule

(* blackbox *) module filler10u;

endmodule

(* blackbox *) module filler4u;

endmodule

(* blackbox *) module filler1u;

endmodule

(* blackbox *) module corner;

endmodule

(* blackbox *) module delay_line_D4_O1_6P000 (clk_i,
    clk_o,
    delay_i);
input clk_i;
output [0:0] clk_o;
input [3:0] delay_i;
endmodule
