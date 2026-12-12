Minimize EDAP on SKY130 HD `microwatt` (`/workspace/microwatt-fp64`) by balancing `ext_clk` period (`FC_PRIMARY_PERIOD_PS`), FP64 program energy, and outer silicon area while leaving `jtag_tck` at 100 ns.

Shrink the 2,920 × 3,520 µm perimeter along X and Y independently so all 141 ports hold their edge order, and place or legally rotate the six immutable macros (two `multiply_add_64x64`, FP regfile, caches, and `RAM512`) to avoid long detours or dense `met1`–`met5` bottlenecks. Refresh `unithd` rows, halos, and supply rails for clean PowerISA replay in `routed.odb`.

---

# Microwatt FP64 Processor

Implement the 64-bit PowerISA `microwatt` processor in SKY130 HD: 53,176 standard cells and six hard macros (53,182 instances, 54,078 nets) inside a 2,920 by 3,520 um starting die (1,657 `unithd` row segments, `li1` through `met5`). The six macros are two `multiply_add_64x64` blocks (integer execution and FPU), one `Microwatt_FP_DFFRFile` floating-point register file, two `RAM32_1RW1R` cache SRAMs (I-cache and D-cache), and one `RAM512` main memory SRAM.

Work in `/workspace/microwatt-fp64`. The mapped top is `microwatt` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `ext_clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (15000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Keep all six immutable macro instances, masters, and Liberty timing views intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with all 141 signal pins: 96 GPIO on north (`met2`), 14 SPI flash on east (`met3`), 21 SimpleBus on south (`met2`), and 10 clock/reset/UART/JTAG on west (`met3`). Honor the dual-clock SDC: `ext_clk` and virtual `vclk_ext_clk` at 15,000 ps nominal (3.96 ns latency, 0.25 ns uncertainty, 0.15 ns transition, 3.0 ns input/output delays on core I/Os), plus logically exclusive `jtag_tck` and `vclk_jtag_tck` at 100 ns (1.525 ns latency, 20 ns JTAG I/O delays). Enforce `set_max_fanout 10`, `sky130_fd_sc_hd__inv_2` input drive, 0.03344 pF output load, and 0.95/1.05 early/late timing derating.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Post-route simulation boots an SPI flash firmware image on the PowerISA core, squares `1 + 2^-52` and multiplies it by `1 - 2^-52`, stores both rounded binary64 values through the data cache into `RAM512`, reads back and compares all 64 bits of each result, and outputs a GPIO signature derived from input `257`. Verification checks GPIO data, GPIO output enables, and SPI flash fetch addresses and bus ownership at the boundary pins.

Run `make check` for the workload documented in `workload/WORKLOAD.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
