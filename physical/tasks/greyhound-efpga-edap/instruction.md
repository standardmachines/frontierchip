Optimize Greyhound's 160-tile IHP SG13G2 `eFPGA` (`/workspace/greyhound-efpga`) for minimal EDAP across `UserCLK` (`FC_PRIMARY_PERIOD_PS`), outer silicon area, and energy per SRAM peripheral access.

Contract the macro-free 2,263.2 × 3,511.68 µm rectangle separately along X and Y so all 1,888 perimeter ports (including the seven east-edge SRAM banks) stay ordered by side. Trade tighter `LUT4AB`, `DSP`, and `RegFile` packing against switch-matrix wire capacitance and delay, reworking `CoreSite` rows, keepouts, and PDN straps cleanly for `routed.odb`.

---

# Greyhound eFPGA Fabric

Greyhound's 160-tile FABulous embedded FPGA (`eFPGA`) maps 249,695 IHP SG13G2 standard cells across 253,878 nets with zero internal hard macros, starting at 2,263.2 × 3,511.68 µm (921 `CoreSite` rows, 1,888 boundary pins). The tile array spans `LUT4AB`, `DSP`, `RegFile`, `IHP_SRAM`, `N_IO`, `W_IO`, `S_CPU_IF`, `S_CPU_IRQ`, `S_WARMBOOT`, and north/south termination columns. Fourteen external `RM_IHPSG13_1P_1024x16_c2_bm_bist` SRAMs connect as seven 32-bit banks along the east `Tile_X10Y*` ports.

Work in `/workspace/greyhound-efpga`. The mapped top is `eFPGA` on `ihp-sg13g2`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `UserCLK` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (20000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
