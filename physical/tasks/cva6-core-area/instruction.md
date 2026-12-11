The ASAP7 `cva6` core (`cv32a65x`) lives in `/workspace/cva6-core` on a 156.706 × 156.706 µm starting die with a 924 ps `main_clk` (`clk_i`) budget. Pull outer X and Y edges inward independently on grid to minimize silicon area while preserving all 962 signal pins in sequence on their original sides.

All eight immutable FakeRAM7 L1 cache macros can move and re-orient legally, and standard-cell rows, halos, and power straps remain freely tunable under PDN signoff. Finish with a timing-closed, DRC-free `routed.odb` verified on RV32 boot.

---

# CVA6 Application Core

Implement the RV32 superscalar `cva6` core (`cv32a65x` configuration: RVC, RVB, Zcb, CV-X-IF, 8 scoreboard entries, 8 PMP entries, 64-bit AXI4 interface) in ASAP7 7.5-track RVT/LVT/SLVT (`asap7sc7p5t_28_{R,L,SL}`) within a 156.706 by 156.706 um starting die: 98,527 mapped instances (108,876 DEF components including tap and endcap cells). Eight FakeRAM7 SRAM macros form the two-way L1 caches: 2x `fakeram7_64x256` (I-cache data and user bits), 2x `fakeram7_64x25` (I-cache tags), 2x `fakeram7_128x64` (HPDcache write-through data banks), and 2x `fakeram7_64x28` (HPDcache directory arrays).

Work in `/workspace/cva6-core`. The mapped top is `cva6` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/asap7/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 924 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Close single-clock timing on `main_clk` at port `clk_i` (924 ps nominal in `constraints/924ps.sdc`) while honoring `set_max_fanout 10 [current_design]`. Preserve all 962 signal pins (`M4`/`M5`) plus `VDD`/`VSS` supply connectivity, all eight immutable FakeRAM7 macro instances and masters (locations, legal orientations, keepouts, rows, and PDN are tunable), and the code/data address map, cacheability rules, and AXI4 memory protocol across the `M2`-`M7` signal and `M4`-`M7` clock stack.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Post-route simulation boots an RV32 program from cached AXI ROM at `0x8000_0000` with uncached RAM at `0x4000_0000` and console/exit registers at `0x1000_0000`. The firmware tests integer multiplication, byte and halfword stores, signed and unsigned loads, and memory fencing, then writes `ok\n` and exit status zero; verification checks console output, exit status, checksum, and final memory contents.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 workload/replay.py --work /tmp/cva6-boot --jobs 2
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
