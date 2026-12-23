Chipyard’s four-hart `ChipTop` cluster (Nangate45, `/workspace/quadrocket-cluster`) begins at 3,120 × 3,120 µm with 261 FakeRAM macros. Shrink outer silicon area as far as clean closure allows at 10,000 ps on `clock_uncore`, 10 ns on `serial_tl_0_clock_in`, and 80 ns on `jtag_TCK`.

Pull die width and height inward independently on grid without disturbing perimeter pin order on any edge. Repack, shift, and legally re-orient all 261 immutable SRAM macros, adjust keepouts, regenerate placement rows, and construct a legal supply network. Verify five-clock timing, DRC, and antennas in a `routed.odb` that passes hosted four-hart coherence checks.

---

# QuadRocket Coherent Cluster

Chipyard's `QuadRocketConfig` emits the four-hart RV64 `ChipTop` cluster on Nangate45: four Rocket tiles with private L1 instruction and data caches connected through TileLink coherence to a 512 KiB shared inclusive L2 cache, an on-chip scratchpad, AXI4 external memory port, serial TileLink, UART, and JTAG debug transport. The frozen netlist totals 638,468 mapped instances: 638,207 standard cells (85,733 flip-flops) and 261 FakeRAM macros on a 3,120 × 3,120 µm starting die with 26,737 placement rows in `geometry/fixed.def`. The 261 macros comprise 149 `fakeram45_1024x32` (152.19 × 107.80 µm: 128 L2 cache banks, five directory slices, and 16 scratchpad banks), 64 `fakeram45_512x64` (152.57 × 113.40 µm: 32 L1 D-cache and 32 L1 I-cache data slices), 24 `fakeram45_64x32` D-cache tag slices (20.14 × 61.60 µm), and 24 `fakeram45_64x28` I-cache tag slices (20.14 × 61.60 µm). All 363 signal pins (125 inputs, 238 outputs, plus `VDD` and `VSS`) distribute evenly around the perimeter (90 north, 91 south, 91 east, 91 west).

Work in `/workspace/quadrocket-cluster`. The mapped top is `ChipTop` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff. Signoff times `closure-clocks/10000000fs.sdc`.

## Clock and Floorplan

Close setup and hold on `clock_uncore` at 10000 ps. Routed replay uses 10000 ps. Minimize outer die rectangle area.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

The issued SDC declares three asynchronous clock groups starting low with a shared time origin and 100 ps clock uncertainty each: `{clock_uncore axi4_mem_0_clock clock_tap}` (with `clock_uncore` retaining a 50% duty cycle with the rising edge at half the active target period and the two divide-by-one forwarded generated clocks), `{serial_tl_0_clock_in}` held at 10 ns (`{5 10}`), and `{jtag_TCK}` held at 80 ns (`{40 80}`), with max fanout capped at 20. External I/O uses `BUF_X1` drivers (40.9838 ps input slew) on all inputs and a 0.974659 fF pin load on all 238 outputs, with zero min/max external delay: 282 AXI4 memory pins timed to `axi4_mem_0_clock`, the two forwarded clock outputs (`axi4_mem_0_clock`, `clock_tap`) timed to `clock_uncore`, 68 serial TileLink and two UART pins to `serial_tl_0_clock_in`, `jtag_TDI`/`jtag_TMS` on falling `jtag_TCK` (`jtag_TDO` rising), and `reset_io`/`jtag_reset`/`custom_boot` on falling `clock_uncore`. Keep all 363 interface pins, all 261 immutable macro instances and masters (their locations, legal orientations, keepouts, rows, and PDN are tunable), and all five clock definitions intact.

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

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `quadrocket-cluster-area` (`quadrocket-cluster`, `area`) with `make submit`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. It may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Submit a clean route with `make submit` and confirm acceptance with `make status`. Keep a backup of your best `routed.odb` and reserve space for a final checkpoint.

Compare outer die footprint while preserving pin edges and ordering. Recheck timing, power delivery and routing after each resize. Before the deadline, confirm your smallest legal route is the latest accepted checkpoint.
