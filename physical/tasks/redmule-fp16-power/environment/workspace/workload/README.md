# RedMulE public tile diagnostic

Run the following command from the public kit root with Python 3 and Icarus Verilog on PATH.

```sh
python3 workload/check.py
```

The simulation applies five signed, dense normal-range binary16 input tiles to the mapped 8 × 4 compute array. It checks eight result lanes, the exception flags of all 32 computing elements, and their ready and valid signals against expectations generated with Berkeley SoftFloat. Each tile uses one IEEE rounding mode and applies two cycles of backpressure. Successful completion requires 92 accepted cycles and 10 stalled cycles. The diagnostic checks that the VCD covers all 105 clock periods.

Operands in the sampled tiles are multiples of 2⁻¹² and weights are signed quarter-integers. The directed bias is half an ULP at one. Every nonzero exact product or partial sum is at least the smallest binary16 normal in magnitude. The normal-range workload checks every flag on every valid beat.

The pinned design has a separate underflow discrepancy outside this range. The smallest normal times the FP16 number immediately below one rounds to `0x0400` at nearest-even. Berkeley SoftFloat returns underflow and inexact (`0x03`), and the engine returns inexact alone (`0x01`). Reproduce the independent failing diagnostic from the same kit root.

```sh
iverilog -g2012 -s tb -o /tmp/redmule-fp16-corner.vvp cells.v mapped.v workload/tiles/tb.sv
vvp /tmp/redmule-fp16-corner.vvp +underflow_boundary
```

The diagnostic writes a typed DUT failure and its reason to `completion.json`, reports the observed result and flags, and exits with status 1 on the pinned design.
