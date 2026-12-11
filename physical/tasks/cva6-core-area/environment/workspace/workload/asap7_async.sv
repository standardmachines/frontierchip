// The fast-corner ASAP7 DFFASRHQN Liberty views define QN as IQN, next_state=!D,
// clear=!SETN, preset=!RESETN and clear_preset_var1=L for all three thresholds.
`define CVA6_ASAP7_ASYNC_FF(CELL) \
module CELL(input wire CLK, D, RESETN, SETN, output reg QN); \
  wire clear = !SETN; \
  wire preset = !RESETN && SETN; \
  always @(posedge CLK or posedge clear or posedge preset) \
    if (clear) QN <= 1'b0; \
    else if (preset) QN <= 1'b1; \
    else QN <= !D; \
endmodule
`CVA6_ASAP7_ASYNC_FF(DFFASRHQNx1_ASAP7_75t_R)
`CVA6_ASAP7_ASYNC_FF(DFFASRHQNx1_ASAP7_75t_L)
`CVA6_ASAP7_ASYNC_FF(DFFASRHQNx1_ASAP7_75t_SL)
`undef CVA6_ASAP7_ASYNC_FF
