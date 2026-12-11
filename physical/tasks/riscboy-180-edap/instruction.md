Optimize GF180MCU-D `chip_top` (`/workspace/riscboy-180`, dual-Hazard3 console) for lowest EDAP across `clk_sys` (`FC_PRIMARY_PERIOD_PS`), outer die area, and energy per LCD pixel while keeping `dck` at 50 ns.

Resize the 3,932 × 5,122 µm pad-framed die along width and height independently so all 74 pads stay ordered on their original edges alongside the four corner slots. Inside the ring, pack or rotate the 30 immutable SRAMs and three marking blocks to shorten PPU/APU wiring without starving 9-track routing or IR drop, delivering verified `routed.odb`.

---

# RISCBoy-180 Game Console

Implement the full-chip GF180MCU-D `chip_top` console: 65,948 9-track 5V standard cells (`gf180mcu_fd_sc_mcu9t5v0`) plus 111 physical macro and I/O components (66,059 total instances, 66,279 nets) inside a 3,932 by 5,122 um die (`3,048 x 4,238 um` core, 3,694 row segments). Internal blocks comprise 30 SRAM macros (28x `gf180mcu_fd_ip_sram__sram512x8m8wm1` for 16 IRAM, 8 APU RAM, and 4 PPU scanline buffer banks; 2x `gf180mcu_fd_ip_sram__sram256x8m8wm1` for PPU palette RAM) and 3 marking blocks (`chip_id`, `name_plate`, `wafer_space_logo`), framed by a 74-pad I/O ring (53 `bi_t`, 3 `in_s`, 8 `dvdd`, 10 `dvss`: 20 East, 17 North, 17 South, 20 West) and 4 corner cells (`gf180mcu_fd_io__cor`).

Work in `/workspace/riscboy-180`. The mapped top is `chip_top` on `gf180mcuD`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk_sys` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (41667 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Preserve the four corner slots and the 74-pad I/O ring contract in `closure-geometry.json`, while keeping all 30 internal SRAM macro instances and masters (and three marking blocks) intact with tunable locations, legal orientations, rows, keepouts, and PDN inside the pad ring. Close `clk_sys` anchored at `i_chip_core.clkroot_sys_u.magic_clkroot_anchor_u/Z` (41,666.667 ps / 24 MHz nominal, variable `CLK_SYS_PERIOD`) alongside independent debug clock `dck` at `pad_DCK/PAD` (50 ns / 20 MHz). Whenever `CLK_SYS_PERIOD` changes, `clk_sys`-domain I/O delays (`GPIO` 0.50x, `AUDIO` 0.65x, `LCD_DAT`/`LCD_DC` 0.70x, `LCD_CLK` 0.20x), the `dck`-to-`clk_sys` CDC `set_max_delay` (`2.0x CLK_SYS_PERIOD`), and external async SRAM `0.50x`/`1.5x` period terms scale proportionally alongside the constant 25 ns SRAM access time and 2.5 ns WE-to-address margin, while `dck` (`DIO` 0.50x 50 ns) stays nominal. Honor `magic_falsepath_anchor_u/Z` and `LCD_BL` false paths and hold-false-pathed CDC bounds.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The 20 MHz `DCK`/`DIO` debug interface loads and starts three graphics programs in external asynchronous SRAM exercising full-width scanlines, a live palette rewrite, and two-axis pixel doubling. Post-route verification checks each program's debug-UART completion signature alongside all 4,608 tagged LCD transfers carrying 2,304 output pixels at the pads.

Run `make check` for the workload documented in `workload/replay_graphics.txt`, or invoke it directly:

```sh
sh workload/replay_graphics.sh
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
