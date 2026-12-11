Target lowest EDAP on macro-free SKY130HD `trainable_nn` (`/workspace/trainable-neural-network`), jointly trading `wb_clk_i` cycle (`FC_PRIMARY_PERIOD_PS`), outer silicon area, and energy per training-and-inference sequence.

Resize the 1,500 × 2,000 µm die along both axes on grid so all 607 `met2` Caravel ports stay ordered by side, compacting the 64-bit fixed-point backprop and multiply datapaths without forcing `met1`–`met5` detours or heavy buffer insertion. Refresh `unithd` rows, halos, and supply straps, then verify timing, DRC, and all 44 Wishbone readbacks in `routed.odb`.

---

# Trainable Neural Network

The SKY130HD `trainable_nn` mapped netlist contains 102,974 standard-cell instances, 103,581 nets, and zero hard macros inside a 1,500 × 2,000 µm die with 727 `unithd` rows and 607 `met2` signal pins (Caravel user-project footprint: 32-bit Wishbone slave, 128-bit logic analyzer input/output/enable buses, 38-bit GPIO buses, and 3 IRQ outputs). The core implements a trainable two-input, two-hidden-layer, two-output network with twelve fixed-point synapses, 64-bit fixed-point arithmetic, two reduced-precision multiply paths, approximate softmax inference, and on-chip backpropagation.

Work in `/workspace/trainable-neural-network`. The mapped top is `trainable_nn` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `wb_clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (200000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`wb_clk_i` runs at 200 ns (200,000 ps nominal) with 0.15 ns clock transition, 0.25 ns clock uncertainty, 40 ns input and output port delays, `sky130_fd_sc_hd__inv_2/Y` input drivers, 0.0334 pF (33.4 fF) output pin loads, 0.95 early / 1.05 late timing derates, and a design-wide `max_fanout` limit of 10. `set_case_analysis 1` on `la_oenb[0]` and `la_oenb[1]` selects `wb_clk_i` and `wb_rst_i` through the clock/reset muxes. Preserve the registered `wbs_ack_o` handshake, 64-bit fixed-point datapath, both reduced-precision multiply paths, and clock/reset selection.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Over the 32-bit Wishbone slave interface, the host loads all twelve initial weights and two input features, executes a forward inference pass, and trains the network against the class opposite the initial tie-break prediction using on-chip backpropagation. It then reads back all twelve updated weights and runs two more inferences across both input axes to check output probabilities and predicted classes. Replay validates 44 Wishbone readbacks along with rising and falling edges of the registered `wbs_ack_o` acknowledgment on every transaction.

Run `make check` for the workload documented in `workload/WISHBONE.md`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
