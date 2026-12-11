Co-optimize IHP SG13G2 `tpu_top` (`/workspace/tpu8x8`, 8×8 INT8 systolic array) for minimum EDAP across `clk` (`FC_PRIMARY_PERIOD_PS`), matrix-multiply energy, and outer silicon footprint.

Pull the spacious 2,400 × 2,400 µm die inward along X and Y independently keeping side order intact on the four top-level pins (`clk`, `srstn`, `tpu_start`, `tpu_done`), and pack or rotate the eight immutable weight, activation, and INT16 output SRAMs around the systolic fabric to cut wire capacitance without creating congested macro channels. Update rows, keepouts, and supply rails before matrix-multiply signoff in `routed.odb`.

---

# TPU8x8 Systolic Array

The IHP SG13G2 130 nm `tpu_top` mapped netlist contains 48,879 instances (48,871 standard cells and 8 hard single-port SRAM macros) on a 2,400 × 2,400 µm die with four top-level signal pins (`clk`, `srstn`, `tpu_start`, `tpu_done`). The core executes signed INT8 matrix multiplication across an 8 × 8 systolic array feeding quantization and write-out logic. Two 256 × 64-bit macros (`RM_IHPSG13_1P_256x64_c2_bm_bist`, 2 KB each) hold packed weight and activation banks, while six 64 × 64-bit macros (`RM_IHPSG13_1P_64x64_c2_bm_bist`) store three 128-bit saturated INT16 output banks (A, B, and C, two macros per bank).

Work in `/workspace/tpu8x8`. The mapped top is `tpu_top` on `ihp-sg13g2`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `recipe/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (40000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`clk` is constrained to 40 ns (40,000 ps nominal), with 1.0 ns input delay on `srstn` and `tpu_start` and 1.0 ns output delay on `tpu_done`. Keep all eight immutable SRAM macro instances, masters, pin connections, bank assignments, and anti-diagonal write order intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and active memory reads and writes follow the supplied SRAM power views.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The functional replay executes signed INT8 matrix multiplication (data matrix multiplied by transposed weight matrix) with mixed-sign operands and overflow patterns that saturate in both positive and negative directions. Across a 3,920,000 ps activity window at 40 ns, verification checks all 384 signed saturated INT16 results stored across the six output SRAM banks (A0/A1, B0/B1, C0/C1) and confirms that untouched addresses in every bank remain unmodified.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
