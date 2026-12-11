Handing off Nangate45 `swerv_wrapper` in `/workspace/swerv-eh1` on a 1,100 × 1,000 µm die with 28 SRAM macros. Meet 2,000 ps on `core_clock` (`clk`) while reducing energy per 64-word memory signature as low as physical sign-off allows.

Outer die dimensions and all 1,416 south-edge `metal6` pin coordinates stay locked. Inside that perimeter, move or flip any of the 28 immutable FakeRAM45 banks, rework rows and halos, and refine a compliant power mesh. Submit `routed.odb` at minimal energy after timing, DRC, and AXI/DCCM checks pass.

---

# SweRV EH1 RISC-V Core

Implement the Nangate45 `swerv_wrapper` (SweRV EH1 dual-issue RV32 core) inside a 1,100 by 1,000 um starting die (`die_dbu [0, 0, 2200000, 2000000]` at 2,000 DBU/um, 699 placement rows). The netlist contains 99,455 standard cells (including 396 `CLKGATE_X1` clock gates) and 28 FakeRAM45 SRAM macros (99,483 instances, 114,917 nets): 8x `fakeram45_2048x39` DCCM data banks, 16x `fakeram45_256x34` I-cache data banks, and 4x `fakeram45_64x21` I-cache tag banks, with 1,416 signal pins placed on `metal6` along the south edge (`x = 200` to `1,000 um`).

Work in `/workspace/swerv-eh1`. The mapped top is `swerv_wrapper` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 2000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
