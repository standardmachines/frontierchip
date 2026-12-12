Find the top clean frequency for Nangate45 `NV_nvdla` in `/workspace/nvdla-small`. Hold `dla_csb_clk` at 3,700 ps and minimize `FC_PRIMARY_PERIOD_PS` on `dla_core_clk`; every signoff-clean period is valid, whether faster or slower than the 5,000 ps nominal replay cycle.

Outer 8,626.57 × 8,955.80 µm dimensions and all 538 boundary ports remain locked. Inside that large floorplan, you may re-arrange or legally rotate all 107 immutable dual-port RAM wrappers, re-lay cell rows with halos, and wire a compliant supply mesh. Hand off the shortest clean cycle in `routed.odb` passing CSB/DBB inference replay.

---

# NVDLA Small Inference Engine

The Nangate45 `NV_nvdla` mapped netlist implements the small inference configuration with 64 INT8 MACs across 402,345 instances (402,238 standard cells, including 89,020 flip-flops, and 107 dual-port memory macros) and 502,407 signal nets on an 8,626.57 × 8,955.80 µm die with 538 signal pins. The 107 macros span 16 wrapper masters: 64 `RAMPDP_256X64_GL_M2_D2` convolution-buffer banks, 16 `RAMDP_16X64_GL_M1_E2`, 8 `RAMPDP_128X18_GL_M2_D2`, 4 `RAMDP_8X66_GL_M1_E2`, 2 each of `RAMDP_128X6_GL_M2_E2`, `RAMDP_16X16_GL_M1_E2`, and `RAMDP_16X66_GL_M1_E2`, and 1 each of 9 auxiliary FIFO and accumulator masters. A host configures layers over the CSB bus, the engine streams tensors across the DBB AXI interface, and `dla_intr` signals completion.

Work in `/workspace/nvdla-small`. The mapped top is `NV_nvdla` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `dla_core_clk` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (5000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
