Co-optimize macro-free SKY130HD `GcdWrapper` (`/workspace/xgcd-1024`, 1,024-bit extended-GCD accelerator) for minimum EDAP across `clk` (`FC_PRIMARY_PERIOD_PS`), die area, and operation energy while leaving `jtag` (`io_in[29]`) at 1,000,000 ps.

Contract the 3,253.12 × 3,253.12 µm canvas along width and height independently keeping all 40 west and 76 east `met3` ports in sequence, balancing dense packing of the 67k full adders and 40k flops against `met1`–`met5` carry-save congestion and switching capacitance. Rebuild `unithd` rows, keepouts, and supply rails before JTAG Bézout checks in `routed.odb`.

---

# 1,024-Bit Extended GCD Accelerator

SKY130 HD `GcdWrapper` implements a 1,024-bit iterative carry-save extended-GCD accelerator (`pre_processing`, `update_a_b`, `update_a_b_odd`, `update_bezout`, `update_bezout_odd`, `termination_condition`, `post_processing`), `AhaResetSync` reset synchronization, and a JTAG TAP/scan interface across 568,355 mapped standard cells and 639,016 nets (5,191,551.61 um^2 cell area, zero hard macros). The netlist includes 67,468 full adders, 3,095 half adders, 40,479 flip-flops, and 22 `sdlclkp` clock-gate cells inside an issued 3,253.12 x 3,253.12 um die (1,150 rows of 6,800 `unithd` sites).

Work in `/workspace/xgcd-1024`. The mapped top is `GcdWrapper` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (100000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
