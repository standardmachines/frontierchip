Pack CORE-V's `hpdcache_wrapper` (Nangate45, `/workspace/core-v-hpdcache`) into the smallest legal silicon box holding `clk_i` at 10,000 ps. Starting out at 950 × 950 µm with 36 `fakeram45_64x64` SRAMs, contract width and height on grid independently while preserving every side's port sequence.

Repack, relocate, and legally rotate all 36 immutable SRAM banks, refresh cell rows, revise halos, and build a signoff-clean PDN across the compacted core before signing off L1 cache replay, timing, and DRC in `routed.odb`.

---

# CORE-V L1 Data Cache

The Nangate45 `hpdcache_wrapper` implements OpenHW's four-way, 16 KiB high-performance L1 data cache with 64-byte lines, two concurrent requester ports, dirty writeback, atomic memory operations, and an out-of-order backing-memory interface. The netlist contains 62,415 mapped instances (62,379 standard cells and 36 `fakeram45_64x64` macros, each 77.9 × 62.2 µm, alongside 6,448 `TAPCELL_X1` cells in `seed.def`) on a 950 × 950 µm starting die with 2,413 placement rows. Initially, the 36 macros form a regular nine-column by four-row grid: 32 data-array banks across the west eight columns and four tag/directory banks along the east column (x=831.9 µm), separated by 21.1 µm vertical column gaps and three 206.6 µm horizontal logic bands. All 1,896 signal pins (997 inputs, 899 outputs, plus `VDD` and `VSS`) sit on all four edges (400 west, 600 east, 496 south, 400 north).

Work in `/workspace/core-v-hpdcache`. The mapped top is `hpdcache_wrapper` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` clocks `clk_i` at 10,000 ps (100 MHz nominal; external port delays stay constant when the primary period tightens) with 0.50 ns max and 0.10 ns min input delay on non-clock inputs, 0.50 ns max and -0.10 ns min output delay on all outputs, a `BUF_X1` (pin `Z`) external driving cell on non-clock inputs, and a 3.898 fF load on every output. All 36 `fakeram45_64x64` macros use active-high chip enable (`ce=1`), active-high write enable (`we=1`), and masked writes (`sram-semantics.json`). Keep all 36 macro instances and masters intact (their locations, legal orientations, rows, keepouts, and PDN are tunable), and preserve tag/data equivalence and requester-to-response ID pairing when both requester ports and memory refills run simultaneously.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The supplied cache replay drives 35 tagged cache requests over 4,000 cycles at seed 21 across both active requester ports, mixing 20 reads, 10 dirty writebacks, conflicting misses, and one atomic add while the backing-memory model reorders eligible responses. Verification checks every returned requester ID, transaction ID, load value, and atomic result, plus the final bytes written back to backing memory.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
