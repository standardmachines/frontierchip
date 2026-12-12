Balance silicon area, inference energy, and `dla_core_clk` period (`FC_PRIMARY_PERIOD_PS`) for minimal EDAP on Nangate45 `NV_nvdla` (`/workspace/nvdla-small`), holding `dla_csb_clk` steady at 3,700 ps.

Compact the sprawling 8,626.57 × 8,955.80 µm die independently on grid preserving edge sequence across all 538 ports, and cluster or rotate the 107 immutable dual-port RAM wrappers around the 64 INT8 MACs to slash wire capacitance without inducing routing hotspots. Update rows, keepouts, and PDN straps, closing timing, DRC, and DMA replay in `routed.odb`.

---

# NVDLA Small Inference Engine

The Nangate45 `NV_nvdla` mapped netlist implements the small inference configuration with 64 INT8 MACs across 402,345 instances (402,238 standard cells, including 89,020 flip-flops, and 107 dual-port memory macros) and 502,407 signal nets on an 8,626.57 × 8,955.80 µm die with 538 signal pins. The 107 macros span 16 wrapper masters: 64 `RAMPDP_256X64_GL_M2_D2` convolution-buffer banks, 16 `RAMDP_16X64_GL_M1_E2`, 8 `RAMPDP_128X18_GL_M2_D2`, 4 `RAMDP_8X66_GL_M1_E2`, 2 each of `RAMDP_128X6_GL_M2_E2`, `RAMDP_16X16_GL_M1_E2`, and `RAMDP_16X66_GL_M1_E2`, and 1 each of 9 auxiliary FIFO and accumulator masters. A host configures layers over the CSB bus, the engine streams tensors across the DBB AXI interface, and `dla_intr` signals completion.

Work in `/workspace/nvdla-small`. The mapped top is `NV_nvdla` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `dla_core_clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (5000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`dla_core_clk` runs at 5.000 ns (5,000 ps nominal) and `dla_csb_clk` stays at 3.700 ns with an asynchronous clock-group exclusion between them. SDC sets 30 ps input transitions on all inputs, 1.0 fF loads on all outputs, and 0 ns port delays on DBB AXI signals (`dla_core_clk`), CSB and interrupt signals (`dla_csb_clk`), and reset, test, and RAM power-bus inputs (both clocks). Memory wrappers expose M7/M8 interface layers, M9 supply contacts, and clock-to-Q tables on 913 read outputs (dynamic wrapper energy is uncharacterized). Keep all 107 immutable macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and preserve simultaneous same-address read/write behavior.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The functional replay drives the `nv_small` inference engine at 1,700 ps on `dla_core_clk` and 3,700 ps on `dla_csb_clk`. A host programs convolution, scaling, and pooling layers through CSB registers while tensors transfer over the external DBB AXI memory interface. Verification checks the completion interrupt and status registers for each layer and compares every DMA output byte, including saturated tensor entries, against the reference output.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
