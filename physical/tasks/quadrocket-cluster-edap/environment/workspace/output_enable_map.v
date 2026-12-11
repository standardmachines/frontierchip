// Map Yosys active-high output enable onto Nangate45's active-high high-impedance pin.
module \$_TBUF_ (input A, E, output Y);
  wire disable_output;
  \$_NOT_ invert_enable (.A(E), .Y(disable_output));
  TBUF_X1 _TECHMAP_REPLACE_ (.A(A), .EN(disable_output), .Z(Y));
endmodule
