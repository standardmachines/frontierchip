Drive PULP's 6×8 AXI4 crossbar (`axi_bc12`, Nangate45, `/workspace/pulp-axi-crossbar`) as fast as clean timing holds by minimizing `FC_PRIMARY_PERIOD_PS` on `clk_i`; any positive closed period is valid, and 10,000 ps is only the replay reference.

No hard macros live here; keep the 1,000 × 1,000 µm outer frame and all 4,648 `metal5`–`metal7` boundary pin locations exact. Inside that square, feel free to rework standard-cell rows, adjust blockages, and tailor supply straps within PDN signoff limits to untangle dense mux-tree routing. Hand back your quickest `routed.odb` clearing extracted setup, hold, DRC, antennas, and all 156 AXI4 transactions.

---

# PULP AXI4 Crossbar

The Nangate45 top module `axi_bc12` wraps PULP's `axi_xbar` configured for six 64-bit AXI4 initiators (`s_*`) and eight 64-bit targets (`m_*`) with `CUT_ALL_AX` channel register slices enabled. The flattened netlist comprises 124,320 standard cells across 163,985 nets with no hard macros, heavily dominated by 50,694 `MUX2_X1` cells (over 40% of the design) and 37,477 sequential elements (37,476 `DFFR_X1` flip-flops). The initial 1000.0 × 1000.0 µm die (1,000,000 µm², 699 placement rows, 4,202 `TAPCELL_X1` cells) assigns 4,648 signal pins (2,188 inputs, 2,460 outputs on `metal5`–`metal7`) by role: three initiators on West (975 pins), three initiators plus `clk_i` and `rst_ni` on South (977 pins), four targets on East (1,348 pins), and four targets on North (1,348 pins).

Work in `/workspace/pulp-axi-crossbar`. The mapped top is `axi_bc12` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk_i` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` clocks `clk_i` at 10.000 ns (10,000 ps nominal) and holds constant absolute I/O timing: inputs carry 0.50 ns max and 0.10 ns min delay, outputs carry 0.50 ns max and -0.10 ns min delay, all non-clock inputs use a `BUF_X1/Z` driving cell, and all outputs drive 3.898 fF. Preserve the `CUT_ALL_AX` register-slice configuration, target address map, independent ready/valid handshakes across all five AXI4 channels (`AW`, `W`, `B`, `AR`, `R`), and the declared perimeter pin contract.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Gate-level simulation runs 4,000 cycles at 10 ns with six independent initiators driving concurrent reads and writes across eight backpressured targets plus unmapped error regions (colliding on targets 0 and 1 before spanning all windows) under independent stalls on all five AXI4 channels. Verification completes 144 mapped transactions (96 reads / 192 read beats, 48 writes / 96 write beats) plus 12 decode-error transactions, checking target selection, byte strobes, data integrity, and same-ID response ordering.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
