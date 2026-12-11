Crank `clk` (with paired virtual `ext_clk`) on Nangate45 `Vortex` (`/workspace/vortex-simt`, four-warp RV32IMF SIMT GPU) as fast as clean closure permits via `FC_PRIMARY_PERIOD_PS`—any positive integer period is valid, with no 1,250 ps minimum.

Keep the 1,720 × 1,720 µm boundary box and all 3,497 signal port positions locked throughout. Inside that canvas, freely re-seat or legally rotate the 36 immutable instruction-cache, data-cache, and shared-memory SRAM banks, refresh core sites alongside halos, and construct a compliant PDN mesh. Hand back your fastest `routed.odb` passing timing, DRC, and four-warp SIMT replay.

---

# Vortex Single-Core SIMT GPU

The Nangate45 `Vortex` netlist implements a single-core RV32IMF SIMT GPU (no L2 cache) running four warps of four threads each, including integer and FPnew execution lanes, warp scheduling, local shared memory, instruction and data caches, and a memory coalescer. Its 637,141 mapped instances (637,105 standard cells and 36 FakeRAM macros, plus 13,959 `TAPCELL_X1` cells in `seed.def`) occupy a 1,720 × 1,720 µm starting die with 3,185 placement rows. Initially, the 36 macros (orientation N) sit in three islands: 16 `fakeram45_256x32` instruction-cache slices (78.66 × 64.40 µm) in a 4x4 west block, 16 `fakeram45_128x64` two-bank data-cache slices (78.28 × 70.00 µm) in a 4x4 east block, and four `fakeram45_1024x32` local shared-memory banks (152.19 × 107.80 µm) in one northern row. Boundary I/O spans 3,497 signal pins (1,711 inputs, 1,786 outputs, plus `VDD` and `VSS`): 1,415 south (`cp_mem`, `mem_rsp`, `mem_req`, DCR), 800 east (`mem_rsp`, `mem_req`, DCR), 681 north (`mem_rsp`, `mem_req`, `cp_mem`, `reset`, `start`), and 601 west (`mem_req`, `cp_mem`, `busy`, `clk`).

Work in `/workspace/vortex-simt`. The mapped top is `Vortex` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (1250 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
