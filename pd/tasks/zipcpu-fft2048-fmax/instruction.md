Push `i_clk` on Nangate45 `fftmain` (`/workspace/zipcpu-fft2048`, 766k-cell pipelined 2,048-point complex FFT) to its quickest legal cycle via `FC_PRIMARY_PERIOD_PS`—there is no 10,000 ps floor, so lock in any clean period early and iterate faster.

The 1,630 × 1,630 µm outer die box and all 76 perimeter signal pin coordinates remain exact. Inside that boundary, feel free to relocate or legally flip the four immutable `fakeram45_2048x39` bit-reversal SRAM macros, refresh placement rows with halos, and build an IR-drop-clean power grid across the eleven pipeline stages. Deliver your fastest clean `routed.odb` passing timing, DRC, and 6,144-bin bit-exact FFT replay.

---

# ZipCPU 2,048-Point FFT

Nangate45 `fftmain` implements a fully pipelined 2,048-point radix-2 decimation-in-frequency complex FFT across 766,264 mapped instances on a 1,630 x 1,630 um die. Eleven pipeline stages (`stage_2048` through `stage_8` with shift-and-add multipliers `OPT_HWMPY=0`, `qtrstage` `stage_4`, and `laststage` `stage_2`) widen complex words from 30 bits (two 15-bit signed values) to 42 bits (two 21-bit signed values) with convergent rounding; their stage delay buffers (`imem`/`omem`) and nine twiddle ROMs (`cmem_2048.hex` through `cmem_8.hex`) map to movable standard cells. At the output tail, `revstage` (`permutation_ram`) instantiates four `fakeram45_2048x39` hard SRAM macros (206.91 x 219.80 um each) as a two-page, two-slice double buffer with a clock-enable output-hold register.

Work in `/workspace/zipcpu-fft2048`. The mapped top is `fftmain` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `i_clk` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
