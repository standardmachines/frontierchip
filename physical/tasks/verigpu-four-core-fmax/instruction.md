Maximize `clk` speed on Nangate45 `gpu_card` (`/workspace/verigpu-four-core`, four-core RISC-V GPU) by tuning `FC_PRIMARY_PERIOD_PS` down to the shortest clean period you can close; there is no 1,200 ps minimum speed requirement, and any signoff-legal route is valid. Hold the 828.81 × 828.81 µm outer box and all 134 boundary pin positions exact.

Within that box, re-seat or rotate all 12 immutable `small_mem` SRAMs, edit or remove the eight soft blockages, and tune rows plus a signoff-legal power grid. Deliver your shortest clean cycle in `routed.odb` passing timing, DRC, and four-core kernel replay.

---

# VeriGPU Four-Core GPU

The Nangate45 `gpu_card` mapped netlist contains 73,425 instances (73,413 standard cells and 12 `small_mem` SRAM macros measuring 75.56 × 149.125 µm each) and 86,495 nets on an 828.81 × 828.81 µm die with 590 rows, 8 initial soft placement blockages, and 134 signal pins spread across all four edges on metal5 (west/east) and metal6 (south/north). Four RISC-V GPU cores with integer and floating-point pipelines share a round-robin memory arbiter (`gpu_controller`) accessing the twelve hard SRAM banks and four inferred banks, while a 32-bit host interface handles kernel loading, halt status, and result readback.

Work in `/workspace/verigpu-four-core`. The mapped top is `gpu_card` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (1200 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

The issued SDC constrains `clk` with 0.24 ns (240 ps) input delay on `cpu_in_data`, `cpu_recv_instr`, and `rst` and 0.24 ns output delay on `cpu_out_ack`, `cpu_out_data`, `halt`, `out`, `outen`, and `outflen`. Preserve the acknowledged host protocol, round-robin arbitration order, SRAM read timing, the four inferred banks, and all twelve immutable `small_mem` macro instances and masters (their locations, legal orientations, soft blockages, rows, and PDN are tunable).

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The host loads distinct operands across eight of the twelve physical `small_mem` banks and launches a four-core arithmetic and memory kernel through the shared round-robin arbiter. After all four cores complete and assert `halt`, each core has stored two result words into its assigned destination bank. Replay verifies host output events along with both result words read back from all four destination banks across twelve bank readback checks.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
