Greyhound's macro-free 160-tile `eFPGA` fabric (IHP SG13G2, `/workspace/greyhound-efpga`) occupies a 2,263.2 × 3,511.68 µm die. Hold `UserCLK` at 20,000 ps and minimize energy per completed SRAM peripheral access.

The 2,263.2 × 3,511.68 µm border and 1,888 signal ports remain pinned. Tune `CoreSite` rows, halos, and supply rails freely within IR-drop and connectivity requirements. Deliver your lowest-energy `routed.odb` with clean timing, zero DRC or antenna faults, and passing RV32 peripheral simulation.

---

# Greyhound eFPGA Fabric

Greyhound's 160-tile FABulous embedded FPGA (`eFPGA`) maps 249,695 IHP SG13G2 standard cells across 253,878 nets with zero internal hard macros, starting at 2,263.2 × 3,511.68 µm (921 `CoreSite` rows, 1,888 boundary pins). The tile array spans `LUT4AB`, `DSP`, `RegFile`, `IHP_SRAM`, `N_IO`, `W_IO`, `S_CPU_IF`, `S_CPU_IRQ`, `S_WARMBOOT`, and north/south termination columns. Fourteen external `RM_IHPSG13_1P_1024x16_c2_bm_bist` SRAMs connect as seven 32-bit banks along the east `Tile_X10Y*` ports.

Work in `/workspace/greyhound-efpga`. The mapped top is `eFPGA` on `ihp-sg13g2`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `UserCLK` at 20000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Single clock `UserCLK` (20,000 ps nominal) carries 0.15 ns clock transition, 0.25 ns uncertainty, propagated clock modeling, constant 4.0 ns input and output delays on all signal ports, `sg13g2_buf_4` (`X`) input drivers, 0.006 pF output pin loads, and a `max_fanout` cap of 10. Preserve `FrameData`, `FrameStrobe`, `UserCLK`, forwarded `CLK_SRAM`, CPU peripheral/IRQ/warmboot interfaces, every east-side SRAM address, byte-mask, enable, tie, and data port, and all fourteen external SRAM wrappers.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Loads the 3,746-word SRAM peripheral bitstream through `FrameData` and `FrameStrobe`, writes and confirms a distinct marker word in each of the seven paired SRAM banks after a warm-up read, and runs Greyhound's upstream RV32 firmware (`access_peripheral_sram.hex`, entry `0x80`). Verifies every address and data word across 224 writes and 224 reads (32 words per bank), peripheral-mode write behavior, and the final UART `Ok!` output.

Run `make check` for the workload documented in `workload/COLLECTION-CHECK.md`, or invoke it directly:

```sh
python3 workload/collection_check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
