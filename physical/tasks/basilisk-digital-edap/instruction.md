Co-optimize `basilisk_digital_core` (IHP SG13G2, `/workspace/basilisk-digital`) for lowest energy-delay-area product (EDAP) across `clk_i` (`FC_PRIMARY_PERIOD_PS`), workload energy, and outer die footprint while holding the peripheral JTAG, RTC, serial-link, and USB domains nominal.

Pull the 5,429.28 × 4,675.86 µm borders in along X and Y without disturbing side order on all 119 pins, balancing CVA6 cache-to-iDMA wirelength against SRAM-channel congestion across the 24 banks and two HyperBus delay lines without over-buffering. Sign off timing, DRC, and SoC firmware replay in `routed.odb`.

---

# Basilisk Digital SoC

Implement `basilisk_digital_core` in IHP SG13G2: 674,215 standard cells (including 82,660 flip-flops) and 26 hard macros (674,241 instances, 675,606 nets) inside a 5,429.28 by 4,675.86 um starting die (1,454 `CoreSite` rows). The macro inventory comprises 24 single-port SRAMs (4x `RM_IHPSG13_1P_2048x64_c2_bm_bist`, 8x `RM_IHPSG13_1P_512x64_c2_bm_bist`, 12x `RM_IHPSG13_1P_256x48_c2_bm_bist`) plus two `delay_line_D4_O1_6P000` HyperBus delay blocks serving the 64-bit CVA6 core, two-way caches, iDMA, AXI crossbar, HyperBus, serial link, USB, VGA, SPI, I2C, and GPIO peripherals.

Work in `/workspace/basilisk-digital`. The mapped top is `basilisk_digital_core` on `ihp-sg13g2`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (11000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Keep all 26 hard-macro instances and masters intact while tuning their locations, legal orientations, keepouts, rows, and power grid, and preserve the 119 digital signal ports (`Metal2` south, `Metal3` west/east) plus `VDD`/`VSS` supply connections. Honor the full multi-clock SDC: `clk_sys` on `clk_i` (11,000 ps nominal, variable `TCK_SYS`), `clk_jtg` (`jtag_tck_i`, 40 ns), `clk_rtc` (`rtc_i`, 50 ns), `clk_sli` (`slink_rcv_clk_i`, 44 ns), `clk_usb` (`usb_clk_i`, 20 ns), `clk_hyp_rwdsi` (`hyper_rwds_i`, tracking `TCK_SYS`, rising at 1.833 ns and falling at 7.333 ns at 11 ns), and the divide-by-4 serial-link generated clocks `clk_gen_slo_drv`, `clk_gen_slo_sel`, and `clk_gen_slo` (`TCK_SLO = 4 * TCK_SYS`, with clock propagation stopped at the four serial-link DDR mux selects and eight HyperBus DDR mux selects). Whenever `TCK_SYS` changes, `clk_sys`-domain I/O delays, `0.20x TCK_SYS` CDC `set_max_delay` bounds, `min(TCK_SYS, TCK_JTG)` DMI reset-controller CDC bounds, `0.30x min(TCK_SYS, TCK_USB)` USB-to-system CDC bounds, HyperBus windows, and I2C `set_data_check` windows scale with `TCK_SYS`, while `clk_jtg`, `clk_rtc`, `clk_sli`, `clk_usb`, `0.30x TCK_USB` system-to-USB CDC bounds, and `TCK_SLI` reset-synchronizer bounds remain nominal. Maintain asynchronous clock groups, 0.1 ns clock uncertainty, 0.2 ns clock transition, `sg13g2_buf_1` input drive, 0.00226339 pF output loads (0.01810712 pF on `hyper_dq_oe_o`), 2-cycle multicycle exceptions on VGA/SPI/`hyper_reset_no`, and 0.55 ns DDR I/O skew on HyperBus/serial link.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Post-route simulation runs firmware on the CVA6 core and iDMA engine, transferring 4,608 bytes across on-chip memory, verifying 2,304 words and six guard values, and checking 864 CPU loads. The test also executes 24 external two-device HyperRAM halfword reads/writes and validates all 32 bytes of the GPIO output packet, with negative checks rejecting corrupted DQ returns or displaced DMA writes.

Run `make check` for the workload documented in `workload/check.txt`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
