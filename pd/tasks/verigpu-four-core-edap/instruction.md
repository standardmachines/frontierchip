Balance `clk` period (`FC_PRIMARY_PERIOD_PS`), outer die area, and per-kernel energy for lowest EDAP on Nangate45 `gpu_card` (`/workspace/verigpu-four-core`, four-core RISC-V GPU).

Trim the 828.81 × 828.81 µm borders along width and height independently preserving edge order on all 134 perimeter pins, and compact or legally rotate the 12 immutable `small_mem` SRAMs around the round-robin `gpu_controller` arbiter to cut bank-to-core wirelength without congesting channels. Revise the eight soft halos, rows, and supply mesh, verifying timing, DRC, and 12-bank readbacks in `routed.odb`.

---

# VeriGPU Four-Core GPU

The Nangate45 `gpu_card` mapped netlist contains 73,425 instances (73,413 standard cells and 12 `small_mem` SRAM macros measuring 75.56 × 149.125 µm each) and 86,495 nets on an 828.81 × 828.81 µm die with 590 rows, 8 initial soft placement blockages, and 134 signal pins spread across all four edges on metal5 (west/east) and metal6 (south/north). Four RISC-V GPU cores with integer and floating-point pipelines share a round-robin memory arbiter (`gpu_controller`) accessing the twelve hard SRAM banks and four inferred banks, while a 32-bit host interface handles kernel loading, halt status, and result readback.

Work in `/workspace/verigpu-four-core`. The mapped top is `gpu_card` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (1200 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
