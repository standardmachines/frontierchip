Cut EDAP on Nangate45 `swerv_wrapper` (`/workspace/swerv-eh1`, dual-issue RV32 core) by jointly minimizing `clk` (`core_clock`) period via `FC_PRIMARY_PERIOD_PS`, outer die footprint, and energy per 64-word memory signature.

Scale the 1,100 × 1,000 µm canvas inward on grid keeping all 1,416 south-edge `metal6` pins ordered, and place or legally flip the 28 immutable FakeRAM45 DCCM and I-cache banks to shorten fetch/load paths without congesting south-edge AXI escape wiring. Tune rows, halos, and PDN before verifying AXI/DCCM signature replay in `routed.odb`.

---

# SweRV EH1 RISC-V Core

Implement the Nangate45 `swerv_wrapper` (SweRV EH1 dual-issue RV32 core) inside a 1,100 by 1,000 um starting die (`die_dbu [0, 0, 2200000, 2000000]` at 2,000 DBU/um, 699 placement rows). The netlist contains 99,455 standard cells (including 396 `CLKGATE_X1` clock gates) and 28 FakeRAM45 SRAM macros (99,483 instances, 114,917 nets): 8x `fakeram45_2048x39` DCCM data banks, 16x `fakeram45_256x34` I-cache data banks, and 4x `fakeram45_64x21` I-cache tag banks, with 1,416 signal pins placed on `metal6` along the south edge (`x = 200` to `1,000 um`).

Work in `/workspace/swerv-eh1`. The mapped top is `swerv_wrapper` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (2000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Close single-clock timing on `core_clock` at port `clk` (2,000 ps / 500 MHz nominal in the issued SDC) with uniform 0.4 ns input and output delays across all AXI (`dma_axi`, `ifu_axi`, `lsu_axi`, `sb_axi`), trace, JTAG, and control ports. Keep all 28 immutable SRAM macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with clock-gating, reset/test behavior, and south-edge pin ordering across `metal2` through `metal10`.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Post-route simulation boots an RV32 program from AXI ROM, writes 64 distinct words into the DCCM banks, reads them back in reverse order, and streams the words plus a completion signature over AXI. Verification checks AXI addresses, byte strobes, data values, instruction retirement, and active accesses across all 8 DCCM, 16 I-cache data, and 4 I-cache tag SRAM banks.

Run `make check` for the workload documented in `workload/check.txt`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
