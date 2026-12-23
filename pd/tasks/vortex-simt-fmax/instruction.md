Crank `clk` (with paired virtual `ext_clk`) on Nangate45 `Vortex` (`/workspace/vortex-simt`, four-warp RV32IMF SIMT GPU) as fast as clean closure permits via `FC_PRIMARY_PERIOD_PS`. Any clean whole-picosecond period is valid, with no 3,000 ps minimum.

Keep the 1,720 × 1,720 µm boundary box and all 3,497 signal port positions locked throughout. Inside that canvas, freely re-seat or legally rotate the 36 immutable instruction-cache, data-cache, and shared-memory SRAM banks, refresh core sites alongside halos, and construct a compliant PDN mesh. Hand back your fastest `routed.odb` passing timing, DRC, and hosted four-warp SIMT replay.

---

# Vortex Single-Core SIMT GPU

The Nangate45 `Vortex` netlist implements a single-core RV32IMF SIMT GPU (no L2 cache) running four warps of four threads each, including integer and floating-point execution lanes, warp scheduling, local shared memory, instruction and data caches, and a memory coalescer. Its 637,141 mapped instances (637,105 standard cells and 36 FakeRAM macros, plus 13,959 `TAPCELL_X1` cells in `seed.def`) occupy a 1,720 × 1,720 µm starting die with 3,185 placement rows. Initially, the 36 macros (orientation N) sit in three islands: 16 `fakeram45_256x32` instruction-cache slices (78.66 × 64.40 µm) in a 4x4 west block, 16 `fakeram45_128x64` two-bank data-cache slices (78.28 × 70.00 µm) in a 4x4 east block, and four `fakeram45_1024x32` local shared-memory banks (152.19 × 107.80 µm) in one northern row. Boundary I/O spans 3,497 signal pins (1,711 inputs, 1,786 outputs, plus `VDD` and `VSS`): 1,415 south (`cp_mem`, `mem_rsp`, `mem_req`, DCR), 800 east (`mem_rsp`, `mem_req`, DCR), 681 north (`mem_rsp`, `mem_req`, `cp_mem`, `reset`, `start`), and 601 west (`mem_req`, `cp_mem`, `busy`, `clk`).

Work in `/workspace/vortex-simt`. The mapped top is `Vortex` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff.

## Clock and Floorplan

Maximize `clk` frequency by minimizing its period. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 3000 ps. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one.

Keep the die boundary and perimeter interface pin locations exact. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

`constraints.sdc` clocks `clk` and virtual I/O clock `ext_clk` at 3,000 ps nominal (333 MHz, both tracking the primary clock period together), with 25 ps uncertainty on `clk`, and I/O delays referenced to `ext_clk` of 2.08% of the submitted period (62.5 ps at nominal) on all 1,710 non-clock inputs and all 1,786 outputs. Keep the single-core no-L2 configuration, all 36 immutable macro instances, masters, and SRAM hierarchy intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and preserve the memory service schedule for both contiguous transfers and divergent gathers.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 1.10 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within 151.3815 µm horizontally and 2.8 µm vertically, measured as the gaps between their boxes. The same tap must meet both limits.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `vortex-simt-fmax` (`vortex-simt`, `fmax`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Frequency alone determines the objective for a passing route. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Recheck timing, supply and routing legality at each shorter period. Before the deadline, confirm that your fastest legal route and matching period are the latest accepted checkpoint.
