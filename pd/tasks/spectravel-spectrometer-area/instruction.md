Spectravel's macro-free SKY130 HD spectrometer (`user_project_wrapper`, `/workspace/spectravel-spectrometer`) starts in the 2,920 × 3,520 µm Caravel template. Pull that outer silicon footprint down as tightly as possible while closing `wb_clk_i` cleanly at 50,000 ps (20 MHz).

Contract horizontal and vertical Caravel borders on grid while maintaining each pin's assigned side and sequence. Regenerate legal `unithd` rows, adjust keepouts, and build a signoff-legal PDN for the smaller outline. Verify timing, DRC, antennas, and the 128-word golden spectrum cleanly in `routed.odb`.

---

# Spectravel Digital Spectrometer

SKY130 HD `user_project_wrapper` integrates `user_proj_example`, bridging a Wishbone slave to AXI4 (`wbm2axisp` and `skidbuffer`) to drive `SpectrometerTest`: a programmable signal generator/oscillator, streaming 128-point FFT, magnitude stage, multi-frame spectrum accumulator, and byte-serial output selector. The mapped netlist holds 110,581 standard cells (19,889 rising-edge `dfxtp_4` registers on `wb_clk_i` and 191 `conb_1` ties) across 110,988 nets with zero hard macros, placed inside the 2,920 x 3,520 um Caravel user-area template (1,286 rows of 6,323 `unithd` sites).

Work in `/workspace/spectravel-spectrometer`. The mapped top is `user_project_wrapper` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `wb_clk_i` at 50000 ps. Minimize verified outer die rectangle area.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
