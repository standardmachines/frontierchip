Squeeze SKY130 HD `microwatt` (`/workspace/microwatt-fp64`) from its 2,920 × 3,520 µm seed with `ext_clk` held at 15,000 ps and `jtag_tck` at 100 ns.

Trim X and Y die boundaries independently on grid, keeping the 141 GPIO, SPI, SimpleBus, and control pins in order on their assigned edges. Pack, shift, and legally re-orient the six immutable hard macros alongside tunable keepouts, rebuilt `unithd` rows, and a compliant power mesh. Sign off cleanly on timing, DRC, and PowerISA FP64 simulation in `routed.odb`.

---

# Microwatt FP64 Processor

Implement the 64-bit PowerISA `microwatt` processor in SKY130 HD: 53,176 standard cells and six hard macros (53,182 instances, 54,078 nets) inside a 2,920 by 3,520 um starting die (1,657 `unithd` row segments, `li1` through `met5`). The six macros are two `multiply_add_64x64` blocks (integer execution and FPU), one `Microwatt_FP_DFFRFile` floating-point register file, two `RAM32_1RW1R` cache SRAMs (I-cache and D-cache), and one `RAM512` main memory SRAM.

Work in `/workspace/microwatt-fp64`. The mapped top is `microwatt` on `sky130hd`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `ext_clk` at 15000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Keep all six immutable macro instances, masters, and Liberty timing views intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with all 141 signal pins: 96 GPIO on north (`met2`), 14 SPI flash on east (`met3`), 21 SimpleBus on south (`met2`), and 10 clock/reset/UART/JTAG on west (`met3`). Honor the dual-clock SDC: `ext_clk` and virtual `vclk_ext_clk` at 15,000 ps nominal (3.96 ns latency, 0.25 ns uncertainty, 0.15 ns transition, 3.0 ns input/output delays on core I/Os), plus logically exclusive `jtag_tck` and `vclk_jtag_tck` at 100 ns (1.525 ns latency, 20 ns JTAG I/O delays). Enforce `set_max_fanout 10`, `sky130_fd_sc_hd__inv_2` input drive, 0.03344 pF output load, and 0.95/1.05 early/late timing derating.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Post-route simulation boots an SPI flash firmware image on the PowerISA core, squares `1 + 2^-52` and multiplies it by `1 - 2^-52`, stores both rounded binary64 values through the data cache into `RAM512`, reads back and compares all 64 bits of each result, and outputs a GPIO signature derived from input `257`. Verification checks GPIO data, GPIO output enables, and SPI flash fetch addresses and bus ownership at the boundary pins.

Run `make check` for the workload documented in `workload/WORKLOAD.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
