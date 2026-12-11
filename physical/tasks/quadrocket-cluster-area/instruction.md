Chipyard’s four-hart `ChipTop` cluster (Nangate45, `/workspace/quadrocket-cluster`) begins at 3,120 × 3,120 µm with 261 FakeRAM macros. Shrink outer silicon area as far as clean closure allows at 10,000 ps on `clock_uncore`, 10 ns on `serial_tl_0_clock_in`, and 80 ns on `jtag_TCK`.

Pull die width and height inward independently on grid without disturbing perimeter pin order on any edge. Repack, shift, and legally re-orient all 261 immutable SRAM macros, adjust keepouts, regenerate placement rows, and construct a legal supply network. Verify five-clock timing, DRC, antennas, and four-hart coherence in `routed.odb`.

---

# QuadRocket Coherent Cluster

Chipyard's `QuadRocketConfig` emits the four-hart RV64 `ChipTop` cluster on Nangate45: four Rocket tiles with private L1 instruction and data caches connected through TileLink coherence to a 512 KiB shared inclusive L2 cache, an on-chip scratchpad, AXI4 external memory port, serial TileLink, UART, and JTAG debug transport. The frozen netlist totals 638,468 mapped instances: 638,207 standard cells (85,733 flip-flops) and 261 FakeRAM macros on a 3,120 × 3,120 µm starting die with 26,737 placement rows in `geometry/fixed.def`. The 261 macros comprise 149 `fakeram45_1024x32` (152.19 × 107.80 µm: 128 L2 cache banks, five directory slices, and 16 scratchpad banks), 64 `fakeram45_512x64` (152.57 × 113.40 µm: 32 L1 D-cache and 32 L1 I-cache data slices), 24 `fakeram45_64x32` D-cache tag slices (20.14 × 61.60 µm), and 24 `fakeram45_64x28` I-cache tag slices (20.14 × 61.60 µm). All 363 signal pins (125 inputs, 238 outputs, plus `VDD` and `VSS`) distribute evenly around the perimeter (90 north, 91 south, 91 east, 91 west).

Work in `/workspace/quadrocket-cluster`. The mapped top is `ChipTop` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clock_uncore` at 10000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

The issued SDC declares three primary clocks starting low with a shared time origin: `clock_uncore` (100 ps uncertainty, retaining a 50% duty cycle with the rising edge at half the active target period), `serial_tl_0_clock_in` held at 10 ns (`{5 10}`), and `jtag_TCK` held at 80 ns (`{40 80}`), plus two divide-by-one generated clocks sourced from `clock_uncore` at `axi4_mem_0_clock` and `clock_tap`. External I/O uses `BUF_X1` drivers (40.9838 ps input slew) on all inputs and a 0.974659 fF pin load on all 238 outputs, with zero min/max external delay: 282 AXI4 memory pins timed to `axi4_mem_0_clock`, 68 serial TileLink and two UART pins to `serial_tl_0_clock_in`, `jtag_TDI`/`jtag_TMS` on falling `jtag_TCK` (`jtag_TDO` rising), and `reset_io`/`jtag_reset`/`custom_boot` on falling `clock_uncore`. Keep all 363 interface pins, all 261 immutable macro instances and masters (their locations, legal orientations, keepouts, rows, and PDN are tunable), and all five clock definitions intact.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The four RV64 Rocket harts boot a coherence firmware image and execute 128 coherent ownership transfers of a shared cache line (32 turns per hart, each turn reading eight 64-bit words and updating the shared line). After completion, the board reads back the final counter, payload, and four per-hart signatures over serial TileLink (six verified words) and scans JTAG `IDCODE` (`00000001`) and `DTMCS` (`00005071`) with uncore, serial TileLink, and JTAG clocks running at 2, 10, and 80 ns.

Run `make check` for the workload documented in `collection-check/README.txt`, or invoke it directly:

```sh
python3 collection-check/rtl.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
