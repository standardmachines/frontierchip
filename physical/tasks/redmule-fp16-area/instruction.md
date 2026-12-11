RedMulE's macro-free 32-PE FP16 array (`redmule_engine`, Nangate45, `/workspace/redmule-fp16`) starts on a 600 × 600 µm canvas. Shrink the silicon rectangle as far as timing closure allows at 10,000 ps on `clk_i`.

Contract X and Y axes on grid without disturbing edge order across the 1,624 wide-bus ports. Re-lay cell rows, adjust halos, and wire a legal PDN matched to the denser core. Close timing, DRC, antennas, and all five IEEE rounding modes in `routed.odb`.

---

# RedMulE FP16 Matrix Engine

The Nangate45 `redmule_engine` mapped netlist contains 107,516 standard cells and zero hard macros inside a 600 × 600 µm die with 1,624 signal pins (792 inputs and 832 outputs, plus `VDD` and `VSS`). It implements a 4 × 8 matrix array of 32 binary16 (FP16) fused multiply-add processing elements with three distributed pipeline registers and staged operation and rounding controls. Wide boundary buses carry 512-bit input activations (`x_input_i`), 64-bit weights (`w_input_i`), 128-bit biases (`y_bias_i`), 128-bit result lanes (`z_output_o`), 160-bit per-PE IEEE exception flags (`status_o`), and 320-bit classification masks (`class_mask_o`).

Work in `/workspace/redmule-fp16`. The mapped top is `redmule_engine` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`clk_i` targets 10 ns (10,000 ps nominal). Port timing uses constant absolute bounds across any clock period: 0.50 ns max and 0.10 ns min input delay, 0.50 ns max and -0.10 ns min output delay, `BUF_X1/Z` driving cells, and 3.898 fF output loads. Preserve the three distributed pipeline registers, staged operation and rounding controls, lane validity, and the full output-ready handshake contract.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The functional replay streams five signed dense normal-range binary16 tiles through the 4 × 8 array over 105 clock periods (92 accepted cycles and 10 stalled cycles, injecting two backpressure cycles per tile). Inputs lie on a 2⁻¹² grid with signed quarter-integer weights and biases chosen to create half-ULP rounding ties at 1, while keeping every exact nonzero intermediate at least as large in magnitude as the smallest normal binary16 value. All five IEEE rounding modes are exercised, and every accepted output lane, all five exception flags across all 32 PEs, and the ready/valid handshakes are verified against Berkeley SoftFloat.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
