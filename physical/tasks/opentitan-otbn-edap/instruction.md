Target minimal EDAP on Nangate45 `otbn` (`/workspace/opentitan-otbn`), co-optimizing `clk_i` period (`FC_PRIMARY_PERIOD_PS`), die footprint, and energy per bignum job while holding `clk_edn_i` at 10 ns and `clk_otp_i` at 41.666 ns.

Pull the 1,300 × 1,300 µm borders inward along both axes keeping all 2,181 ports ordered by side, and seat or rotate the ten immutable `fakeram45_2048x39` DMEM/IMEM banks around the 256-bit datapath to trim wide-bus capacitance without choking channels. Re-lay rows, halos, and supply straps for 256-bit bignum verification in `routed.odb`.

---

# OpenTitan Big Number Accelerator (OTBN)

The Nangate45 `otbn` coprocessor combines 162,698 mapped standard cells (21,769 sequential elements, including 16,582 `DFF_X1` flops and 19,005 `MUX2_X1` muxes) with ten `fakeram45_2048x39` SRAM macros (each 206.91 × 219.80 µm, 162,708 total instances across 186,815 nets) inside a 1300.0 × 1300.0 µm die (1,690,000 µm², 913 rows). Initially, eight SRAMs form the 256-bit ECC-protected data memory (`u_dmem`), with five lanes along the West column at x = 60 µm and three lanes on the lower East column at x = 1030 µm, plus two instruction-memory banks (`u_imem`) above them at x = 1030 µm, leaving a 763 µm central logic corridor. The perimeter holds 2,181 signal pins (1,958 inputs, 223 outputs on `metal5`/`metal6`): 1,074 on South (`kmac_data_i/o`, `keymgr_key_i`), 402 on North (`clk_i`, all three resets, `tl_i`, `keymgr_key_i`, `otbn_otp_key_i`), 400 on East (`keymgr_key_i`, `kmac`), and 305 on West (`tl_o`, `tl_i`, `edn_rnd_i/o`, `edn_urnd_i/o`, `clk_edn_i`, `clk_otp_i`, `intr_done_o`).

Work in `/workspace/opentitan-otbn`. The mapped top is `otbn` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` defines three asynchronous clock domains: primary `clk_i` at 10 ns (10,000 ps nominal), entropy service `clk_edn_i` held at 10 ns, and OTP key service `clk_otp_i` held at 41.666 ns. Every domain applies constant external I/O budgets of 0.50 ns max / 0.10 ns min on inputs and 0.50 ns max / -0.10 ns min on outputs, with `BUF_X1/Z` driving all non-clock inputs and a 3.898 fF load on all outputs. Keep all ten immutable `fakeram45_2048x39` macro instances, masters, and memory configurations intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with the 32×256-bit register file and TileLink/EDN/OTP handshakes.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Gate-level simulation compiles the mapped netlist, Nangate45 cell models, and all ten `fakeram45_2048x39` SRAM models at the three clock periods from `constraints.sdc`. The TileLink host loads a 31-instruction OTBN program (`bn.mulqacc` 256×256-bit multiplication plus `bn.addm` 256-bit modular addition) with reproducible EDN entropy, runs to `ecall`, and verifies return to idle, error status, instruction count (31), and 48 data-memory words covering the 512-bit product and modular sum.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
