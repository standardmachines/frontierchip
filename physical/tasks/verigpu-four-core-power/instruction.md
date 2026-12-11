Take Nangate45 `gpu_card` in `/workspace/verigpu-four-core`, a four-core RISC-V GPU inside an 828.81 × 828.81 µm die with 12 `small_mem` banks. Close `clk` at 3,000 ps (3.0 ns) and minimize verified energy per checked kernel result.

The 828.81 × 828.81 µm border and 134 perimeter pins remain locked. Shift or flip the 12 immutable SRAMs, revise rows with the eight soft halos, and build an IR-drop-clean PDN. Finalize `routed.odb` once 3.0 ns timing, DRC, and 12-bank readbacks prove minimal kernel energy.

---

# VeriGPU Four-Core GPU

The Nangate45 `gpu_card` mapped netlist contains 73,425 instances (73,413 standard cells and 12 `small_mem` SRAM macros measuring 75.56 × 149.125 µm each) and 86,495 nets on an 828.81 × 828.81 µm die with 590 rows, 8 initial soft placement blockages, and 134 signal pins spread across all four edges on metal5 (west/east) and metal6 (south/north). Four RISC-V GPU cores with integer and floating-point pipelines share a round-robin memory arbiter (`gpu_controller`) accessing the twelve hard SRAM banks and four inferred banks, while a 32-bit host interface handles kernel loading, halt status, and result readback.

Work in `/workspace/verigpu-four-core`. The mapped top is `gpu_card` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 3000 ps. Minimize verified workload energy per completed unit of work.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
