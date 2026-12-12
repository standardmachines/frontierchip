ZipCPU's 2,048-point pipelined FFT (`fftmain`, Nangate45, `/workspace/zipcpu-fft2048`) starts at 1,630 × 1,630 µm with four bit-reversal SRAM macros. Compact the outer die rectangle as far as 10,000 ps closure on `i_clk` allows.

Step horizontal and vertical die dimensions inward on grid without reordering any edge's signal ports. Pack, shift, and legally flip the four immutable `fakeram45_2048x39` banks, adjust halos with fresh rows, and synthesize an IR-drop-clean PDN before verifying timing, DRC, and three-frame FFT replay in `routed.odb`.

---

# ZipCPU 2,048-Point FFT

Nangate45 `fftmain` implements a fully pipelined 2,048-point radix-2 decimation-in-frequency complex FFT across 766,264 mapped instances on a 1,630 x 1,630 um die. Eleven pipeline stages (`stage_2048` through `stage_8` with shift-and-add multipliers `OPT_HWMPY=0`, `qtrstage` `stage_4`, and `laststage` `stage_2`) widen complex words from 30 bits (two 15-bit signed values) to 42 bits (two 21-bit signed values) with convergent rounding; their stage delay buffers (`imem`/`omem`) and nine twiddle ROMs (`cmem_2048.hex` through `cmem_8.hex`) map to movable standard cells. At the output tail, `revstage` (`permutation_ram`) instantiates four `fakeram45_2048x39` hard SRAM macros (206.91 x 219.80 um each) as a two-page, two-slice double buffer with a clock-enable output-hold register.

Work in `/workspace/zipcpu-fft2048`. The mapped top is `fftmain` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `i_clk` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Primary clock `clk` on port `i_clk` carries a 10,000 ps (100 MHz) nominal period. Non-clock inputs take 0.50 ns max / 0.10 ns min delay driven by `BUF_X1` (`Z`); outputs take 0.50 ns max / -0.10 ns min delay into a 3.898 fF load. Routing spans `metal2` through `metal10` (`metal4`-`metal10` for clock). Seventy-six signal ports cover `i_clk`, active-high synchronous `i_reset`, `i_ce`, `i_sample[29:0]`, `o_result[41:0]`, and `o_sync`. Keep all four immutable `fakeram45_2048x39` bit-reversal macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable). Preserve bit-exact scaling, convergent rounding, natural output permutation, `i_ce` stall hold behavior, and `o_sync` frame alignment.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The replay drives three contiguous 2,048-point frames (6,144 checked complex bins generated from seed `73`): a single complex impulse, a two-tone complex waveform, and full-scale random complex samples including corner rails `(-16384, 16383)` and `(16383, -16384)`, with `i_ce` stalls injected along the stream. It verifies every 42-bit complex output word bit-exact in natural bit-reversed order along with `o_sync` frame marks against the radix-2 DIF convergent-rounding reference.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
