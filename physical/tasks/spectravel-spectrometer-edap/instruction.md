Balance `wb_clk_i` cycle (`FC_PRIMARY_PERIOD_PS`), outer Caravel footprint, and energy per 128-bin spectrum for lowest EDAP on macro-free SKY130 HD `user_project_wrapper` (`/workspace/spectravel-spectrometer`).

Contract the 2,920 × 3,520 µm Caravel die along X and Y independently while preserving edge order across all 644 ports, tightening placement of the streaming FFT, magnitude, and accumulator logic without triggering `met1`–`met5` detouring or over-driving clock buffers across the 19,889 registers. Rebuild `unithd` rows, keepouts, and PDN before verifying golden spectrum replay in `routed.odb`.

---

# Spectravel Digital Spectrometer

SKY130 HD `user_project_wrapper` integrates `user_proj_example`, bridging a Wishbone slave to AXI4 (`wbm2axisp` and `skidbuffer`) to drive `SpectrometerTest`: a programmable signal generator/oscillator, streaming 128-point FFT, magnitude stage, multi-frame spectrum accumulator, and byte-serial output selector. The mapped netlist holds 110,581 standard cells (19,889 rising-edge `dfxtp_4` registers on `wb_clk_i` and 191 `conb_1` ties) across 110,988 nets with zero hard macros, placed inside the 2,920 x 3,520 um Caravel user-area template (1,286 rows of 6,323 `unithd` sites).

Work in `/workspace/spectravel-spectrometer`. The mapped top is `user_project_wrapper` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `wb_clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (50000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Single clock `wb_clk_i` carries a 50,000 ps (20 MHz) nominal period; the issued SDC sets no external input or output delay lines. Routing uses the five-layer SKY130 stack (`met1` through `met5`) beneath Caravel `met4`/`met5` power rails. Preserve the register map, byte ordering, frame boundaries, ready/valid handshakes, and all 19,889 rising-edge flops. The perimeter carries 644 Caravel pins (Wishbone, 128-bit logic analyzer, 38 GPIO pads, 31 `analog_io`, `user_clock2`, and supply pins), with active byte streaming mapped to `io_out[0]`, `io_in[10:1]`, `io_in[11]`, and `io_out[21:12]`.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The burst replay writes 22 Wishbone configuration registers to select four-frame accumulation, then streams five consecutive copies of a 512-byte input frame (2,560 ready/valid byte transfers) over the Caravel GPIO stream pins. After deasserting input valid, it drains 256 output bytes forming 128 little-endian 16-bit spectrum words and compares both RTL and mapped-netlist outputs in order against `workload/GoldenData.txt`, rejecting any unknown handshake or data bit or stalled drain.

Run `make check` for the workload documented in `workload/SPECTRUM-BURST.md`, or invoke it directly:

```sh
python3 workload/check_burst.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
