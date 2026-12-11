Grab `/workspace/tpu8x8` for IHP SG13G2 `tpu_top`, an 8×8 INT8 systolic array on a 2,400 × 2,400 µm die with eight SRAM macros. Hold `clk` at 40,000 ps (40 ns) and minimize verified energy per matrix multiplication.

Keep the outer frame and all four top-level pin positions locked. Inside, reposition or flip the eight immutable weight, activation, and output SRAMs, adjust rows and keepouts, and tailor a compliant power grid. Hand back `routed.odb` after 40 ns timing, DRC, and all 384 saturated INT16 results verify lowest energy.

---

# TPU8x8 Systolic Array

The IHP SG13G2 130 nm `tpu_top` mapped netlist contains 48,879 instances (48,871 standard cells and 8 hard single-port SRAM macros) on a 2,400 × 2,400 µm die with four top-level signal pins (`clk`, `srstn`, `tpu_start`, `tpu_done`). The core executes signed INT8 matrix multiplication across an 8 × 8 systolic array feeding quantization and write-out logic. Two 256 × 64-bit macros (`RM_IHPSG13_1P_256x64_c2_bm_bist`, 2 KB each) hold packed weight and activation banks, while six 64 × 64-bit macros (`RM_IHPSG13_1P_64x64_c2_bm_bist`) store three 128-bit saturated INT16 output banks (A, B, and C, two macros per bank).

Work in `/workspace/tpu8x8`. The mapped top is `tpu_top` on `ihp-sg13g2`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `recipe/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 40000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`clk` is constrained to 40 ns (40,000 ps nominal), with 1.0 ns input delay on `srstn` and `tpu_start` and 1.0 ns output delay on `tpu_done`. Keep all eight immutable SRAM macro instances, masters, pin connections, bank assignments, and anti-diagonal write order intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and active memory reads and writes follow the supplied SRAM power views.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The functional replay executes signed INT8 matrix multiplication (data matrix multiplied by transposed weight matrix) with mixed-sign operands and overflow patterns that saturate in both positive and negative directions. Across a 3,920,000 ps activity window at 40 ns, verification checks all 384 signed saturated INT16 results stored across the six output SRAM banks (A0/A1, B0/B1, C0/C1) and confirms that untouched addresses in every bank remain unmodified.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
