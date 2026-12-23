SweRV EH1 (`swerv_wrapper`, Nangate45 dual-issue RV32 core) is ready in `/workspace/swerv-eh1` for a clock-speed push. Minimize `FC_PRIMARY_PERIOD_PS` on `clk` (`core_clock`) with no 2,000 ps cutoff (any clean route counts; bank early and tighten) while keeping the 1,100 × 1,000 µm outer box and all 1,416 south-edge pins fixed.

Within the box, re-seat or rotate the 28 immutable FakeRAM45 DCCM/I-cache banks, revise halos alongside rows, and craft a legal supply network. Submit your fastest `routed.odb` clearing setup, hold, DRC, and hosted 64-word memory-signature replay.

---

# SweRV EH1 RISC-V Core

Implement the Nangate45 `swerv_wrapper` (SweRV EH1 dual-issue RV32 core) inside a 1,100 by 1,000 um starting die (`die_dbu [0, 0, 2200000, 2000000]` at 2,000 DBU/um, 699 placement rows). The netlist contains 99,455 standard cells (including 396 `CLKGATE_X1` clock gates) and 28 FakeRAM45 SRAM macros (99,483 instances, 114,917 nets): 8x `fakeram45_2048x39` DCCM data banks, 16x `fakeram45_256x34` I-cache data banks, and 4x `fakeram45_64x21` I-cache tag banks, with 1,416 signal pins placed on `metal6` along the south edge (`x = 200` to `1,000 um`).

Work in `/workspace/swerv-eh1`. The mapped top is `swerv_wrapper` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff. Signoff times `closure-clocks/nominal.sdc`. It does not read `dataset/data/swerv_wrapper/constraint.sdc`, which has different constraints.

## Clock and Floorplan

Maximize `clk` frequency by minimizing its period. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 2000 ps. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one.

Keep the die boundary and perimeter interface pin locations exact. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

Keep the SRAM instance names from the seed. If linking escapes a hierarchy separator, `a/b` and `a\/b` match only when the correspondence is one to one. No other instance, including a standard cell, may use another spelling of the same hard-macro name. Preserve every other character.

Two asynchronous clocks govern timing: `core_clock` on `clk` (2,000 ps / 500 MHz nominal, the sole scalable clock) asynchronous to `jtag_tck` (held at 10.0 ns), with 50 ps clock uncertainty across all clocks, a max fanout of 20, and false paths from `jtag_trst_n`, `rst_l`, and `scan_mode`. JTAG data/mode ports (`jtag_tdi`, `jtag_tms`, `jtag_tdo`) carry 2.0 ns delays on `jtag_tck`, while AXI (`dma_axi`, `ifu_axi`, `lsu_axi`, `sb_axi`, including `[0]`-indexed 1-bit AXI ID buses), trace, and control ports carry `0.2 * core_period` delays (0.4 ns at 2,000 ps nominal) on `core_clock`. Keep all 28 immutable SRAM macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with clock-gating, reset/test behavior, and south-edge pin ordering. Signal and clock routing may use `metal2` through `metal10`.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 1.10 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

The starting layout has no `CORE_WELLTAP` cells, so signoff does not check tap distance.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `swerv-eh1-fmax` (`swerv-eh1`, `fmax`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Frequency alone determines the objective for a passing route. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Recheck timing, supply and routing legality at each shorter period. Before the deadline, confirm that your fastest legal route and matching period are the latest accepted checkpoint.
