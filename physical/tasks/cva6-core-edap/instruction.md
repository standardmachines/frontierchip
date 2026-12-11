Target minimum EDAP on ASAP7 `cva6` (`cv32a65x`, `/workspace/cva6-core`), trading `clk_i` period (`FC_PRIMARY_PERIOD_PS`), outer silicon area, and RV32 boot energy across its RVT/LVT/SLVT standard cells.

Step the 156.706 × 156.706 µm die inward on grid while preserving all 962 `M4`/`M5` pin edges and sequence, and arrange the eight immutable FakeRAM7 L1 cache banks so critical scoreboard paths close cleanly without excessive SLVT leakage or buffer bloat. Tune rows, halos, and supply rails before verifying timing, DRC, and boot checks in `routed.odb`.

---

# CVA6 Application Core

Implement the RV32 superscalar `cva6` core (`cv32a65x` configuration: RVC, RVB, Zcb, CV-X-IF, 8 scoreboard entries, 8 PMP entries, 64-bit AXI4 interface) in ASAP7 7.5-track RVT/LVT/SLVT (`asap7sc7p5t_28_{R,L,SL}`) within a 156.706 by 156.706 um starting die: 98,527 mapped instances (108,876 DEF components including tap and endcap cells). Eight FakeRAM7 SRAM macros form the two-way L1 caches: 2x `fakeram7_64x256` (I-cache data and user bits), 2x `fakeram7_64x25` (I-cache tags), 2x `fakeram7_128x64` (HPDcache write-through data banks), and 2x `fakeram7_64x28` (HPDcache directory arrays).

Work in `/workspace/cva6-core`. The mapped top is `cva6` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/asap7/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (924 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
