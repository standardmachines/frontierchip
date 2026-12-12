Take the OpenCores VGA/LCD controller (`vga_enh_top`, Nangate45, `/workspace/opencores-vga-lcd`) and drive verified energy per display frame down as far as physical sign-off allows at 2,000 ps on `wb_clk_i`, `clk_p_i`, and `clk_p_o`.

Outer die bounds (1,269.64 × 1,269.64 µm) and all 198 four-edge pins stay locked. Inside the box, reposition or flip the 62 immutable SRAM blocks, tune cell rows, halos, and supply straps legally. Return your lowest-energy `routed.odb` clearing three-clock timing, DRC, and two-frame display replay.

---

# OpenCores VGA/LCD Controller

Nangate45 `vga_enh_top` pairs 127,004 standard cells with 62 hard SRAM macros (`50 × memory_block_64x8`, `10 × memory_block_128x8`, and `2 × memory_block_64x24` across `clut_mem` and `line_fifo` slices 1–2) over 151,946 nets on a 1,269.64 × 1,269.64 µm die (905 rows, 198 four-edge signal pins on `metal5`/`metal6`). A Wishbone slave configures raster and bank registers, a Wishbone master fetches framebuffer words, and `vga_fifo_dc` bridges into pixel scanout.

Work in `/workspace/opencores-vga-lcd`. The mapped top is `vga_enh_top` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `wb_clk_i` at 2000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Three clocks govern timing: `wb_clk` on `wb_clk_i` (2,000 ps nominal, the sole scalable clock) alongside `pixel_clk` (`clk_p_i`) and `clk_p_o`, both held at 2.0 ns. Input delays are 0.5 ns on `rst_i` (`pixel_clk`) and `wbs_*` (`wb_clk`); output delays are 0.5 ns on pixel/sync pads (`pixel_clk`) and `wbs_*`/`wb_inta_o` (`wb_clk`). Keep all 62 immutable SRAM macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with Gray-coded CDC paths and framebuffer bus behavior.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

A Wishbone host configures raster timing and framebuffer registers, then switches framebuffer banks across two 64 × 32 frames (64 active lines). Verifies all 4,096 distinct acknowledged framebuffer words on the memory interface alongside all 4,096 visible RGB output samples, active line widths, and frame heights.

Run `make check` for the workload documented in `workload/check.txt`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
