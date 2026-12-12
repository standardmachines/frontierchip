How tightly can SKY130HD `GcdWrapper` (`/workspace/xgcd-1024`, zero hard macros) fit while closing `clk` at 100,000 ps and `jtag` (`io_in[29]`) at 1,000,000 ps? Starting from 3,253.12 × 3,253.12 µm, contract horizontal and vertical die dimensions on grid without reordering the 40 west or 76 east `met3` ports.

Rebuild `unithd` rows, adjust blockages, and synthesize an IR-drop-clean PDN across the denser core. Sign off dual-clock timing, DRC, and 2,049-bit JTAG scan checks in `routed.odb`.

---

# 1,024-Bit Extended GCD Accelerator

SKY130 HD `GcdWrapper` implements a 1,024-bit iterative carry-save extended-GCD accelerator (`pre_processing`, `update_a_b`, `update_a_b_odd`, `update_bezout`, `update_bezout_odd`, `termination_condition`, `post_processing`), `AhaResetSync` reset synchronization, and a JTAG TAP/scan interface across 568,355 mapped standard cells and 639,016 nets (5,191,551.61 um^2 cell area, zero hard macros). The netlist includes 67,468 full adders, 3,095 half adders, 40,479 flip-flops, and 22 `sdlclkp` clock-gate cells inside an issued 3,253.12 x 3,253.12 um die (1,150 rows of 6,800 `unithd` sites).

Work in `/workspace/xgcd-1024`. The mapped top is `GcdWrapper` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 100000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Two clocks govern timing: `core` on `clk` (100,000 ps / 10 MHz nominal) and `jtag` on `io_in[29]` held at 1,000,000 ps (1 MHz). JTAG scan inputs `io_in[28]` and `io_in[32]` carry 5 ns min / 100 ns max delay on `jtag`; scan output `io_out[13]` carries -5 ns min / 100 ns max delay on `jtag`. Routing uses SKY130 `met1` through `met5`. All 116 `met3` pins split across west (40 inputs: `clk`, `rst_n`, `io_in[37:0]`) and east (76 outputs: `io_out[37:0]`, `io_oeb[37:0]`). Preserve reset synchronization, enabled iterative state, the 2,049-bit JTAG scan order, and mapped arithmetic logic.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The replay exercises six operand pairs from `workload/collection_inputs.hex`: a small pair in both operand orders, consecutive large Fibonacci numbers, and three dense near-1,024-bit coprime pairs. For each pair, the testbench shifts two 1,024-bit operands in through the JTAG TAP interface, polls for completion, shifts out the 2,049-bit result (completion bit plus two signed 1,024-bit Bézout coefficients `x` and `y`), and verifies `a*x + b*y == gcd(a, b)` in arbitrary precision.

Run `make check` for the workload documented in `workload/check_mapped.txt`, or invoke it directly:

```sh
python3 workload/check_mapped.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
