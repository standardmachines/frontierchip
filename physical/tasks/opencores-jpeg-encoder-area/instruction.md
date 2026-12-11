Tighten Nangate45 `jpeg_encoder` in `/workspace/opencores-jpeg-encoder` down from 331.52 × 331.52 µm while holding `clk` closed at 1,000 ps. With no hard macros in the netlist, every DCT, divider, and RLE stage packs freely.

Scale X and Y margins down separately on grid, preserving all 47 east-side pins in vertical order. Rebuild rows, revise halos, and construct an IR-drop-clean PDN across the compact canvas. Verify timing, DRC, antennas, and bit-exact JPEG tokens in `routed.odb`.

---

# OpenCores JPEG Encoder

The Nangate45 `jpeg_encoder` (`coef_width = 11`, `di_width = 8`) contains 56,268 mapped standard cells (56,975 components including 707 `TAPCELL_X1` cells) and zero hard macros on a 331.52 × 331.52 µm die with 235 placement rows. Its pipeline connects `fdct`, `zigzag`, the `jpeg_qnr` divider (`div_su`/`div_uu`), and `jpeg_rle` (`jpeg_rle1` plus four-stage `jpeg_rzs`). All 47 signal pins sit on the east edge on `metal5` inside a 25.8 µm vertical band near mid-height.

Work in `/workspace/opencores-jpeg-encoder`. The mapped top is `jpeg_encoder` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 1000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Primary clock `clk` and virtual clock `vclk_clk` track the active clock period (1,000 ps nominal), each with 0.290 ns clock latency; input and output delays scale proportionally as `0.2 * clk_period` relative to `vclk_clk`. Preserve active-low async `rst`, `ena`, the one-cycle `dstrb` lead before 64 block samples, synchronous `qnt_cnt[5:0]`/`qnt_val[7:0]` quantization-table alignment, `douten`, and full 11-bit coefficient precision.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Feeds the `JPG1` binary sample (`sample.bin`) carrying a 64-byte quantization table and 16 complete 8×8 grayscale blocks (samples biased by -128, `dstrb` asserted one cycle ahead of each 64-sample burst) covering both textured image blocks and long zero runs. Compares all 56 valid `(rlen[3:0], size[3:0], amp[11:0])` output tokens in exact order against the reference RTL stream.

Run `make check` for the workload documented in `workload/FORMAT.txt`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
