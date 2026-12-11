Open `/workspace/opentitan-otbn` for OpenTitan's Nangate45 `otbn` bignum engine and minimize the `clk_i` period via integer `FC_PRIMARY_PERIOD_PS`, banking any signoff-clean period early without treating 10,000 ps as a threshold. Hold entropy clock `clk_edn_i` at 10 ns and OTP clock `clk_otp_i` at 41.666 ns.

Outer 1,300 × 1,300 µm dimensions and 2,181 boundary ports stay locked. Re-seat or legally rotate the ten immutable `fakeram45_2048x39` DMEM/IMEM banks, revise rows with halos, and design an IR-drop-clean PDN. Hand off your fastest clean `routed.odb` passing 256-bit bignum replay.

---

# OpenTitan Big Number Accelerator (OTBN)

The Nangate45 `otbn` coprocessor combines 162,698 mapped standard cells (21,769 sequential elements, including 16,582 `DFF_X1` flops and 19,005 `MUX2_X1` muxes) with ten `fakeram45_2048x39` SRAM macros (each 206.91 × 219.80 µm, 162,708 total instances across 186,815 nets) inside a 1300.0 × 1300.0 µm die (1,690,000 µm², 913 rows). Initially, eight SRAMs form the 256-bit ECC-protected data memory (`u_dmem`), with five lanes along the West column at x = 60 µm and three lanes on the lower East column at x = 1030 µm, plus two instruction-memory banks (`u_imem`) above them at x = 1030 µm, leaving a 763 µm central logic corridor. The perimeter holds 2,181 signal pins (1,958 inputs, 223 outputs on `metal5`/`metal6`): 1,074 on South (`kmac_data_i/o`, `keymgr_key_i`), 402 on North (`clk_i`, all three resets, `tl_i`, `keymgr_key_i`, `otbn_otp_key_i`), 400 on East (`keymgr_key_i`, `kmac`), and 305 on West (`tl_o`, `tl_i`, `edn_rnd_i/o`, `edn_urnd_i/o`, `clk_edn_i`, `clk_otp_i`, `intr_done_o`).

Work in `/workspace/opentitan-otbn`. The mapped top is `otbn` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk_i` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
