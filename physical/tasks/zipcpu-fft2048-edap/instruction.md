Target the balanced EDAP knee on Nangate45 `fftmain` (`/workspace/zipcpu-fft2048`, 766k-cell pipelined 2,048-point FFT), jointly minimizing `i_clk` cycle (`FC_PRIMARY_PERIOD_PS`), transform energy, and outer die footprint.

Step the 1,630 × 1,630 µm borders inward along X and Y independently keeping side order on all 76 pins, and place or legally rotate the four immutable `fakeram45_2048x39` bit-reversal SRAMs near `revstage` while keeping the eleven pipeline stages and nine twiddle ROMs compact without routing detours or buffer bloat. Sign off timing, DRC, and 6,144-bin bit-exact transforms in `routed.odb`.

---

# ZipCPU 2,048-Point FFT

Nangate45 `fftmain` implements a fully pipelined 2,048-point radix-2 decimation-in-frequency complex FFT across 766,264 mapped instances on a 1,630 x 1,630 um die. Eleven pipeline stages (`stage_2048` through `stage_8` with shift-and-add multipliers `OPT_HWMPY=0`, `qtrstage` `stage_4`, and `laststage` `stage_2`) widen complex words from 30 bits (two 15-bit signed values) to 42 bits (two 21-bit signed values) with convergent rounding; their stage delay buffers (`imem`/`omem`) and nine twiddle ROMs (`cmem_2048.hex` through `cmem_8.hex`) map to movable standard cells. At the output tail, `revstage` (`permutation_ram`) instantiates four `fakeram45_2048x39` hard SRAM macros (206.91 x 219.80 um each) as a two-page, two-slice double buffer with a clock-enable output-hold register.

Work in `/workspace/zipcpu-fft2048`. The mapped top is `fftmain` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `i_clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
