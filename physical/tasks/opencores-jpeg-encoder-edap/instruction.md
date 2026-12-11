Find the optimal EDAP operating point on macro-free Nangate45 `jpeg_encoder` (`/workspace/opencores-jpeg-encoder`), jointly minimizing `clk` cycle (`FC_PRIMARY_PERIOD_PS`), die footprint, and energy per encoded 8×8 block.

Contract the 331.52 × 331.52 µm die separately in X and Y so all 47 east-edge `metal5` ports stay vertically ordered, balancing compact `fdct`, `zigzag`, and `jpeg_qnr` divider placement against aggressive upsizing or congested routing detours. Tune rows, keepouts, and supply stripes cleanly before verifying timing, DRC, and all 56 JPEG tokens in `routed.odb`.

---

# OpenCores JPEG Encoder

The Nangate45 `jpeg_encoder` (`coef_width = 11`, `di_width = 8`) contains 56,268 mapped standard cells (56,975 components including 707 `TAPCELL_X1` cells) and zero hard macros on a 331.52 × 331.52 µm die with 235 placement rows. Its pipeline connects `fdct`, `zigzag`, the `jpeg_qnr` divider (`div_su`/`div_uu`), and `jpeg_rle` (`jpeg_rle1` plus four-stage `jpeg_rzs`). All 47 signal pins sit on the east edge on `metal5` inside a 25.8 µm vertical band near mid-height.

Work in `/workspace/opencores-jpeg-encoder`. The mapped top is `jpeg_encoder` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (1000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Primary clock `clk` and virtual clock `vclk_clk` track the active clock period (1,000 ps nominal), each with 0.290 ns clock latency; input and output delays scale proportionally as `0.2 * clk_period` relative to `vclk_clk`. Preserve active-low async `rst`, `ena`, the one-cycle `dstrb` lead before 64 block samples, synchronous `qnt_cnt[5:0]`/`qnt_val[7:0]` quantization-table alignment, `douten`, and full 11-bit coefficient precision.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Feeds the `JPG1` binary sample (`sample.bin`) carrying a 64-byte quantization table and 16 complete 8×8 grayscale blocks (samples biased by -128, `dstrb` asserted one cycle ahead of each 64-sample burst) covering both textured image blocks and long zero runs. Compares all 56 valid `(rlen[3:0], size[3:0], amp[11:0])` output tokens in exact order against the reference RTL stream.

Run `make check` for the workload documented in `workload/FORMAT.txt`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
