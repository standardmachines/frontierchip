In `/workspace/coralnpu-scalar`, `CoreMiniAxi` pairs Google's ASAP7 scalar RV32IMF core with two oversized TCM SRAMs (`Sram_512x128` and `Sram_2048x128`) in a 927.342 × 713.070 µm rectangle. Hold the die box and north/south pin locations exact, and minimize `FC_PRIMARY_PERIOD_PS` on `io_aclk` without treating the 6,000 ps nominal rate as a hard target; any signoff-clean period counts.

Move the SRAMs in `R0` as needed, and cell rows, halos, and power straps remain yours to redesign within PDN signoff rules. Deliver the fastest `routed.odb` passing extracted timing, DRC, antennas, and hosted RV32IMF dot-product replay.

---

# Coral NPU Scalar Processor

The ASAP7 `CoreMiniAxi` netlist implements Google's scalar RV32IMF Coral NPU core (107,619 mapped instances: 107,617 standard cells and two hard TCM SRAM macros) inside a 927.342 × 713.070 µm starting floorplan with 7,787 `asap7sc7p5t` placement rows and 16,684 `TAPCELL_ASAP7_75t_R` tap cells. Two large macros occupy most of the initial rectangle in orientation N: `Sram_512x128` for ITCM (176.878 × 691.312 µm at x=10.8, y=10.8 µm, backed by 16 `CoralByteRam512` byte-lane arrays) and `Sram_2048x128` for DTCM (691.312 × 691.312 µm at x=214.2, y=10.8 µm, backed by 64 byte-lane arrays). Standard-cell rows occupy the 26.5 µm central corridor between ITCM and DTCM and the perimeter strips, while all 2,015 signal pins (438 inputs, 1,577 outputs) sit exclusively along the north (969 pins) and south (1,046 pins) edges, carrying the 128-bit AXI master and slave ports, debug interface, scalar log port, clock, reset, interrupt, halt, and fault signals.

Work in `/workspace/coralnpu-scalar`. The mapped top is `CoreMiniAxi` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff.

## Clock and Floorplan

Maximize `io_aclk` frequency by minimizing its period. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 6000 ps. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one.

Keep the die boundary and perimeter interface pin locations exact. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

You may move both TCMs, but the LEF masters `Sram_512x128` and `Sram_2048x128` declare no `SYMMETRY`. Use only `R0` (DEF `N`) for both. The generic `hard_macros` entry in `closure-geometry.json` does not relax the `R0` rule.

`constraints.sdc` uses native ASAP7 Liberty units (ps and fF) and constrains the single clock `io_aclk` at 6,000 ps (167 MHz nominal) with 40 ps clock uncertainty, I/O delays that follow the submitted period (1.67% max and 0.33% min on non-clock inputs, 1.67% max and -0.33% min on all outputs, which is 100, 20, 100 and -20 ps at nominal), 40 ps input transition on all inputs, and a 4 fF output load. Keep both TCM macro instances, immutable masters, and pre-route Liberty timing views intact while tuning their locations, rows, keepouts, and PDN, and preserve all 16 byte-write enables on the 128-bit TCM interfaces so partial stores never disturb disabled byte lanes.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 0.70 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within 15.795 µm horizontally and 0.54 µm vertically, measured as the gaps between their boxes. The same tap must meet both limits.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `coralnpu-scalar-fmax` (`coralnpu-scalar`, `fmax`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Frequency alone determines the objective for a passing route. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Recheck timing, supply and routing legality at each shorter period. Before the deadline, confirm that your fastest legal route and matching period are the latest accepted checkpoint.
