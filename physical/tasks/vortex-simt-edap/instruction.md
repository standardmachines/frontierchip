Seek the lowest-EDAP design point on Nangate45 `Vortex` (`/workspace/vortex-simt`, four-warp RV32IMF SIMT GPU), jointly optimizing `clk` and virtual `ext_clk` (`FC_PRIMARY_PERIOD_PS`), die footprint, and kernel energy.

Resize the 1,720 × 1,720 µm borders along X and Y independently while preserving edge order across all 3,497 ports, and re-seat or flip the 36 immutable I-cache, D-cache, and shared-memory SRAMs so warp-lane and coalescer buses stay concise without routing hotspots. Tune rows, keepouts, and PDN straps before verifying SIMT replay in `routed.odb`.

---

# Vortex Single-Core SIMT GPU

The Nangate45 `Vortex` netlist implements a single-core RV32IMF SIMT GPU (no L2 cache) running four warps of four threads each, including integer and FPnew execution lanes, warp scheduling, local shared memory, instruction and data caches, and a memory coalescer. Its 637,141 mapped instances (637,105 standard cells and 36 FakeRAM macros, plus 13,959 `TAPCELL_X1` cells in `seed.def`) occupy a 1,720 × 1,720 µm starting die with 3,185 placement rows. Initially, the 36 macros (orientation N) sit in three islands: 16 `fakeram45_256x32` instruction-cache slices (78.66 × 64.40 µm) in a 4x4 west block, 16 `fakeram45_128x64` two-bank data-cache slices (78.28 × 70.00 µm) in a 4x4 east block, and four `fakeram45_1024x32` local shared-memory banks (152.19 × 107.80 µm) in one northern row. Boundary I/O spans 3,497 signal pins (1,711 inputs, 1,786 outputs, plus `VDD` and `VSS`): 1,415 south (`cp_mem`, `mem_rsp`, `mem_req`, DCR), 800 east (`mem_rsp`, `mem_req`, DCR), 681 north (`mem_rsp`, `mem_req`, `cp_mem`, `reset`, `start`), and 601 west (`mem_req`, `cp_mem`, `busy`, `clk`).

Work in `/workspace/vortex-simt`. The mapped top is `Vortex` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (1250 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
