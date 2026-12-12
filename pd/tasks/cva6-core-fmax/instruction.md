For ASAP7 `cva6` (`cv32a65x`) in `/workspace/cva6-core`, maximize `main_clk` frequency on `clk_i` by choosing the tightest whole-picosecond `FC_PRIMARY_PERIOD_PS` that closes cleanly—there is no 924 ps cutoff, so start at any legal period and work downward.

Keep the 156.706 × 156.706 µm die box and all 962 `M4`/`M5` signal pins fixed. Inside that perimeter, re-seat or rotate the eight immutable FakeRAM7 L1 banks, update cell rows with halos, and craft an IR-drop-clean PDN across the RVT/LVT/SLVT cells. Return your fastest DRC-clean `routed.odb` passing RV32 boot replay.

---

# CVA6 Application Core

Implement the RV32 superscalar `cva6` core (`cv32a65x` configuration: RVC, RVB, Zcb, CV-X-IF, 8 scoreboard entries, 8 PMP entries, 64-bit AXI4 interface) in ASAP7 7.5-track RVT/LVT/SLVT (`asap7sc7p5t_28_{R,L,SL}`) within a 156.706 by 156.706 um starting die: 98,527 mapped instances (108,876 DEF components including tap and endcap cells). Eight FakeRAM7 SRAM macros form the two-way L1 caches: 2x `fakeram7_64x256` (I-cache data and user bits), 2x `fakeram7_64x25` (I-cache tags), 2x `fakeram7_128x64` (HPDcache write-through data banks), and 2x `fakeram7_64x28` (HPDcache directory arrays).

Work in `/workspace/cva6-core`. The mapped top is `cva6` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/asap7/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk_i` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (924 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
