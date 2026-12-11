Fit PULP's macro-free 6×8 AXI4 crossbar (`axi_bc12`, Nangate45, `/workspace/pulp-axi-crossbar`) into the tightest die rectangle that cleanly meets 10,000 ps on `clk_i`.

Starting from 1,000 × 1,000 µm, contract X and Y dimensions independently on grid without changing pin sequence along any initiator or target edge. Regenerate placement rows, tune keepouts, and construct a legal power grid sized for the compact outline. Finish with a timing-closed, DRC-clean `routed.odb` verified across all five AXI4 channels.

---

# PULP AXI4 Crossbar

The Nangate45 top module `axi_bc12` wraps PULP's `axi_xbar` configured for six 64-bit AXI4 initiators (`s_*`) and eight 64-bit targets (`m_*`) with `CUT_ALL_AX` channel register slices enabled. The flattened netlist comprises 124,320 standard cells across 163,985 nets with no hard macros, heavily dominated by 50,694 `MUX2_X1` cells (over 40% of the design) and 37,477 sequential elements (37,476 `DFFR_X1` flip-flops). The initial 1000.0 × 1000.0 µm die (1,000,000 µm², 699 placement rows, 4,202 `TAPCELL_X1` cells) assigns 4,648 signal pins (2,188 inputs, 2,460 outputs on `metal5`–`metal7`) by role: three initiators on West (975 pins), three initiators plus `clk_i` and `rst_ni` on South (977 pins), four targets on East (1,348 pins), and four targets on North (1,348 pins).

Work in `/workspace/pulp-axi-crossbar`. The mapped top is `axi_bc12` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` clocks `clk_i` at 10.000 ns (10,000 ps nominal) and holds constant absolute I/O timing: inputs carry 0.50 ns max and 0.10 ns min delay, outputs carry 0.50 ns max and -0.10 ns min delay, all non-clock inputs use a `BUF_X1/Z` driving cell, and all outputs drive 3.898 fF. Preserve the `CUT_ALL_AX` register-slice configuration, target address map, independent ready/valid handshakes across all five AXI4 channels (`AW`, `W`, `B`, `AR`, `R`), and the declared perimeter pin contract.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Gate-level simulation runs 4,000 cycles at 10 ns with six independent initiators driving concurrent reads and writes across eight backpressured targets plus unmapped error regions (colliding on targets 0 and 1 before spanning all windows) under independent stalls on all five AXI4 channels. Verification completes 144 mapped transactions (96 reads / 192 read beats, 48 writes / 96 write beats) plus 12 decode-error transactions, checking target selection, byte strobes, data integrity, and same-ID response ordering.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
