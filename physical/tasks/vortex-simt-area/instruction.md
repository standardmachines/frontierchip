Vortex's single-core SIMT GPU (`Vortex`, Nangate45, `/workspace/vortex-simt`) starts on a 1,720 × 1,720 µm canvas holding 36 FakeRAM banks. Shrink the die rectangle as far as 1,250 ps closure on `clk` and `ext_clk` permits.

Scale X and Y margins down on grid without altering edge order across all 3,497 ports. Compact, re-seat, and legally rotate the 36 immutable SRAMs, tweak halos alongside fresh rows, and build a legal supply network. Verify timing, DRC, antennas, and four-warp kernel checks in `routed.odb`.

---

# Vortex Single-Core SIMT GPU

The Nangate45 `Vortex` netlist implements a single-core RV32IMF SIMT GPU (no L2 cache) running four warps of four threads each, including integer and FPnew execution lanes, warp scheduling, local shared memory, instruction and data caches, and a memory coalescer. Its 637,141 mapped instances (637,105 standard cells and 36 FakeRAM macros, plus 13,959 `TAPCELL_X1` cells in `seed.def`) occupy a 1,720 × 1,720 µm starting die with 3,185 placement rows. Initially, the 36 macros (orientation N) sit in three islands: 16 `fakeram45_256x32` instruction-cache slices (78.66 × 64.40 µm) in a 4x4 west block, 16 `fakeram45_128x64` two-bank data-cache slices (78.28 × 70.00 µm) in a 4x4 east block, and four `fakeram45_1024x32` local shared-memory banks (152.19 × 107.80 µm) in one northern row. Boundary I/O spans 3,497 signal pins (1,711 inputs, 1,786 outputs, plus `VDD` and `VSS`): 1,415 south (`cp_mem`, `mem_rsp`, `mem_req`, DCR), 800 east (`mem_rsp`, `mem_req`, DCR), 681 north (`mem_rsp`, `mem_req`, `cp_mem`, `reset`, `start`), and 601 west (`mem_req`, `cp_mem`, `busy`, `clk`).

Work in `/workspace/vortex-simt`. The mapped top is `Vortex` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 1250 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` clocks `clk` and virtual I/O clock `ext_clk` at 1,250 ps nominal (800 MHz, both tracking the primary clock period together), with 25 ps uncertainty on `clk`, 62.5 ps input delay on all 1,711 non-clock inputs and 62.5 ps output delay on all 1,786 outputs referenced to `ext_clk`, and `set_ideal_network` on `reset`. Keep the single-core no-L2 configuration, all 36 immutable macro instances, masters, and SRAM hierarchy intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and preserve the memory service schedule for both contiguous transfers and divergent gathers.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The supplied RV32IMF kernel launches across four warps of four lanes to execute 16 vector sums, 16 gathers with divergent branches, 16 local shared-memory reductions, and 16 hardware lane-identity checks. Verification compares every output word against an independent host memory image and observes kernel completion for each launch.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
