Work out of `/workspace/coralnpu-scalar` on ASAP7 `CoreMiniAxi`, Coral NPU's scalar RV32IMF processor, meeting 2,000 ps on `io_aclk` while pushing total workload energy per scalar program down as far as possible.

Keep the 927.342 × 713.070 µm outline and all 2,015 north/south signal pin locations locked. Inside that frame, reposition or flip the two immutable TCM SRAM macros, adjust `asap7sc7p5t` rows alongside halos and reshape a legal supply network. Deliver a clean, lowest-energy `routed.odb` verified against the 800-byte DTCM oracle.

---

# Coral NPU Scalar Processor

The ASAP7 `CoreMiniAxi` netlist implements Google's scalar RV32IMF Coral NPU core (107,619 mapped instances: 107,617 standard cells and two hard TCM SRAM macros) inside a 927.342 × 713.070 µm starting floorplan with 7,787 `asap7sc7p5t` placement rows and 16,684 `TAPCELL_ASAP7_75t_R` tap cells. Two large macros occupy most of the initial rectangle in orientation N: `Sram_512x128` for ITCM (176.878 × 691.312 µm at x=10.8, y=10.8 µm, backed by 16 `CoralByteRam512` byte-lane arrays) and `Sram_2048x128` for DTCM (691.312 × 691.312 µm at x=214.2, y=10.8 µm, backed by 64 byte-lane arrays). Standard cells start in the 26.5 µm central corridor between ITCM and DTCM and the perimeter strips, while all 2,015 signal pins (438 inputs, 1,577 outputs, plus `VDD` and `VSS`) sit exclusively along the north (969 pins) and south (1,046 pins) edges, carrying the 128-bit AXI master and slave ports, debug interface, scalar log port, clock, reset, interrupt, halt, and fault signals.

Work in `/workspace/coralnpu-scalar`. The mapped top is `CoreMiniAxi` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `io_aclk` at 2000 ps. Minimize verified workload energy per completed unit of work.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints.sdc` sets command units to ns and fF and constrains the single clock `io_aclk` at 2,000 ps (500 MHz nominal) with 40 ps clock uncertainty, 0.10 ns max and 0.02 ns min input delay on non-clock inputs, 0.10 ns max and -0.02 ns min output delay on all outputs, 40 ps input transition on all inputs, and a 4 fF output load. Keep both TCM macro instances, immutable masters, and pre-route Liberty timing views intact while tuning their locations, legal orientations, rows, keepouts, and PDN, and preserve all 16 byte-write enables on the 128-bit TCM interfaces so partial stores never disturb disabled byte lanes.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The supplied RV32IMF workload loads 132 bytes of assembled firmware over 13 beats on the 128-bit AXI slave port (padded with trailing NOPs), configures the boot PC at address zero, and releases the clock gate and reset through the Coral control registers. Executing out of DTCM at `0x10000`, the core runs a 21-element binary32 dot product with separate rounded multiply and add instructions, a strided loop reading input words 12 bytes apart and writing alternating output words after subtraction, and two narrow byte-lane stores, then retires the machine-pause instruction with halt high and fault low after 439 kernel cycles. Functional verification compares all 800 bytes of the DTCM data image, including inputs and untouched guard lanes, against the host oracle.

Run `make check` for the workload documented in `PROGRAM.md`, or invoke it directly:

```sh
python3 program/replay.py --firmware program/kernels.bin
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use measured workload energy from each run to choose the next floorplan, macro-placement, PDN, placement, sizing, CTS, or routing pass inside the fixed die outline, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your lowest-energy legal route is the latest accepted checkpoint before the deadline.
