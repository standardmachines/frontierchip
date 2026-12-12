Your goal in `/workspace/redmule-fp16` is peak clock frequency on Nangate45 `redmule_engine`, a macro-free 32-PE FP16 FMA array inside a 600 × 600 µm die. Minimize `FC_PRIMARY_PERIOD_PS` on `clk_i` as far as extracted timing stays positive; there is no 10,000 ps floor, so any clean closure is valid.

Outer die boundaries and all 1,624 wide-bus pin positions stay fixed. Inside that square, cell rows, halos, and supply rails remain yours to reshape within PDN signoff. Land the shortest integer cycle in `routed.odb` clearing setup, hold, DRC, antennas, and SoftFloat checks.

---

# RedMulE FP16 Matrix Engine

The Nangate45 `redmule_engine` mapped netlist contains 107,516 standard cells and zero hard macros inside a 600 × 600 µm die with 1,624 signal pins (792 inputs and 832 outputs, plus `VDD` and `VSS`). It implements a 4 × 8 matrix array of 32 binary16 (FP16) fused multiply-add processing elements with three distributed pipeline registers and staged operation and rounding controls. Wide boundary buses carry 512-bit input activations (`x_input_i`), 64-bit weights (`w_input_i`), 128-bit biases (`y_bias_i`), 128-bit result lanes (`z_output_o`), 160-bit per-PE IEEE exception flags (`status_o`), and 320-bit classification masks (`class_mask_o`).

Work in `/workspace/redmule-fp16`. The mapped top is `redmule_engine` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk_i` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
