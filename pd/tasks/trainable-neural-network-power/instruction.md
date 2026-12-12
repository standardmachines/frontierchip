Pick up SKY130HD `trainable_nn` in `/workspace/trainable-neural-network`, a pure standard-cell neural network with on-chip training on a 1,500 × 2,000 µm canvas. Meet 200,000 ps on `wb_clk_i` and cut verified energy per training-and-inference pass as low as physical sign-off allows.

The 1,500 × 2,000 µm border and 607 signal pin locations remain locked; reshape `unithd` rows, halos, and legal supply rails to reduce switching across the 64-bit fixed-point datapath. Finalize `routed.odb` after 200 ns timing, DRC, and all 44 Wishbone readbacks verify minimum training energy.

---

# Trainable Neural Network

The SKY130HD `trainable_nn` mapped netlist contains 102,974 standard-cell instances, 103,581 nets, and zero hard macros inside a 1,500 × 2,000 µm die with 727 `unithd` rows and 607 `met2` signal pins (Caravel user-project footprint: 32-bit Wishbone slave, 128-bit logic analyzer input/output/enable buses, 38-bit GPIO buses, and 3 IRQ outputs). The core implements a trainable two-input, two-hidden-layer, two-output network with twelve fixed-point synapses, 64-bit fixed-point arithmetic, two reduced-precision multiply paths, approximate softmax inference, and on-chip backpropagation.

Work in `/workspace/trainable-neural-network`. The mapped top is `trainable_nn` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `wb_clk_i` at 200000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
