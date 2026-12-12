MemPool's four-core `mempool_group` tile (Nangate45) is ready in `/workspace/mempool-tile` on a 1,100 × 1,100 µm die. Hold `clk_i` and virtual `vclk_i` at 6,000 ps while minimizing energy per tile matrix multiplication.

Leave the outer die box and all 1,273 boundary pin positions untouched. You are free to relocate or legally flip all 20 immutable SRAM macros, adjust their soft placement blockages, and optimize standard-cell rows and a signoff-legal power grid. Hand back `routed.odb` after 6,000 ps timing, DRC, and four-core remote-TCDM replay verify lowest energy.

---

# MemPool Compute Tile

The Nangate45 `mempool_group` netlist contains one MemPool compute tile: four RV32 Snitch cores with a shared multiply-divide unit, a four-bank instruction cache, a 16-bank shared TCDM scratchpad, an AXI master interface, and remote TCDM request and response ports. The 146,451 mapped instances (146,431 standard cells and 20 SRAM macros, plus 6,011 `TAPCELL_X1` cells in `seed.def`) start inside a 1,100 × 1,100 µm die with 1,621 placement rows. Initially, sixteen `fakeram45_256x32` scratchpad banks (78.66 × 64.40 µm each) sit in two horizontal rows along the north edge (y=918.3 and 983.0 µm), and four `fakeram45_64x64` instruction-cache banks (77.90 × 62.20 µm each) stack vertically in the southeast corner (x=903.8 µm), each initially surrounded by a soft placement blockage (20 blockages total). Boundary routing covers 1,273 signal pins (571 inputs, 702 outputs, plus `VDD` and `VSS`): 560 west, 364 south, 289 east, and 60 north.

Work in `/workspace/mempool-tile`. The mapped top is `mempool_group` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 6000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` defines `clk_i` and virtual I/O clock `vclk_i` at 6,000 ps nominal (both scaling together whenever the primary period changes), with 60 ps clock uncertainty, 560 ps clock latency on both clocks, 30 ps max clock-path transition, a 16-load max fanout limit across the design, and `set_case_analysis 0` on `scan_enable_i`. Even when the primary clock period changes, the TCDM port budgets stay at their nanosecond values: 2.55 ns on `tcdm_master_*req_*_o` outputs, `tcdm_master_*resp_*_o` outputs, `tcdm_slave_*req_*_o` outputs, and `tcdm_slave_*resp_*` inputs and outputs (with `tcdm_master_*req_*_i` inputs keeping the 0 ns default); 1.95 ns on `tcdm_master_*resp_*_i` inputs; 0.90 ns on `rst_ni`; plus source-matched northeast bypass limits on `tcdm_slave_bypass_resp_ready_i` (0.254/0.252 ns), `tcdm_master_bypass_resp_ready_o` (0.247/0.052 ns), `tcdm_master_bypass_resp_valid_i` (0.246/0.111 ns), and `tcdm_slave_bypass_resp_valid_o` (1.571/0.075 ns). Keep all 20 SRAM macro instances and masters intact (their locations, legal orientations, soft blockages, rows, and PDN are tunable), and preserve remote TCDM traffic arbitration and AXI service behavior.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Four Snitch harts boot an RV32 binary that computes an 8x8 signed integer matrix product in the shared TCDM scratchpad (two rows per hart). Hart zero collects all 64 output entries, emits their checksum (`48134545`) over the AXI console, and verifies all four byte-write lanes across a 16-word stripe before exiting. Simultaneously, two remote requesters on the north and east TCDM ports issue 64 contending writes and 64 cross-reads under response backpressure, confirming returned data, transaction metadata, and at least one arbitration stall.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
