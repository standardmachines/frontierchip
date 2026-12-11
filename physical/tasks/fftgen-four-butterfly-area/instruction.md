Reduce die area on Nangate45 `top_fft` (`/workspace/fftgen-four-butterfly`) while holding `clk` cleanly closed at 10,000 ps. With no hard macros inside the 1,180.28 × 1,183.00 µm starting rectangle, all four butterfly engines and 16 `fft_bank` arrays are freely placeable standard cells.

Shrink width and height separately on grid while keeping all 143 host and control pins sequenced along their original edges. Regenerate rows, refine keepouts, and construct a legal PDN for the compacted die, verifying timing, DRC, and 4,096 FFT bins in `routed.odb`.

---

# FFTGen Four-Butterfly FFT

Nangate45 `top_fft` implements an in-place 1,024-point complex IEEE binary32 floating-point FFT across 374,416 mapped standard-cell instances and 440,371 nets, with zero hard macros and 672,763.21 um^2 of standard-cell area. Four floating-point butterfly units (`BFLY0` through `BFLY3`), eight `round7` bank swizzlers, a twiddle ROM, and `fftctl` share 16 movable 64x64-bit register-based `fft_bank` arrays (14,909 standard cells per bank, 238,544 cells combined). The issued floorplan measures 1,180.28 x 1,183.00 um with 829 rows of 6,106 `FreePDK45_38x28_10R_NP_162NW_34O` sites and 143 signal pins.

Work in `/workspace/fftgen-four-butterfly`. The mapped top is `top_fft` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Primary clock `clk` carries a 10,000 ps (100 MHz) nominal period. All non-clock inputs take 0.50 ns max / 0.10 ns min input delay driven by `BUF_X1` (`Z`); outputs take 0.50 ns max / -0.10 ns min output delay into a 3.898 fF load. Routing spans `metal2` through `metal10` with clocks on `metal4` through `metal10`. Preserve the `round7` permutation, asynchronous combinational `fft_bank` reads, and `negedge write_strobe_n` write paths. Boundary pins sit on four edges: 14 control and address pins on west (`metal3`), 64 `host_data_i` bits on south (`metal2`), 64 `host_data_o` bits on north (`metal2`), and `done` on east (`metal3`).

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The replay loads four 1,024-sample complex binary32 waveforms through the host bus (`host_access_i`, `host_write_i`, `host_addr_i[9:0]`, `host_data_i[63:0]`): a complex impulse, a four-sample signed sparse vector, a complex tone at bin 37, and a dense vector generated with Python MT19937 seed `0x4D463330` on `[-0.5, 0.5)`. After `done` asserts on each transform, it reads out all 1,024 complex bins over `host_data_o[63:0]` (4,096 checked bins total) and verifies every real and imaginary component against the published DFT error bounds.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
