NVDLA's small inference engine (`NV_nvdla`, Nangate45, `/workspace/nvdla-small`) begins on an 8,626.57 × 8,955.80 µm floorplan with 107 memory macros. Pull that die area down as hard as clean closure permits at 5,000 ps on `dla_core_clk` and 3,700 ps on `dla_csb_clk`.

Pull X and Y boundaries inward on grid without changing the order of the 538 signal pins on any edge. Pack all 107 dual-port RAMs in `R0`, tune keepouts, regenerate legal rows, and lay down a compliant PDN. Deliver a timing-clean, DRC-free `routed.odb` that passes hosted inference checks.

---

# NVDLA Small Inference Engine

The Nangate45 `NV_nvdla` mapped netlist implements the small inference configuration with 64 INT8 MACs across 402,345 instances (402,238 standard cells, including 89,020 flip-flops, and 107 dual-port memory macros) and 502,405 signal nets on an 8,626.57 × 8,955.80 µm die with 538 signal pins. The 107 macros span 16 wrapper masters: 64 `RAMPDP_256X64_GL_M2_D2` convolution-buffer banks, 16 `RAMDP_16X64_GL_M1_E2`, 8 `RAMPDP_128X18_GL_M2_D2`, 4 `RAMDP_8X66_GL_M1_E2`, 2 each of `RAMDP_128X6_GL_M2_E2`, `RAMDP_16X16_GL_M1_E2`, and `RAMDP_16X66_GL_M1_E2`, and 1 each of 9 auxiliary FIFO and accumulator masters. A host configures layers over the CSB bus, the engine streams tensors across the DBB AXI interface, and `dla_intr` signals completion.

Work in `/workspace/nvdla-small`. The mapped top is `NV_nvdla` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff.

## Clock and Floorplan

Close setup and hold on `dla_core_clk` at 5000 ps. Routed replay uses 5000 ps. Minimize outer die rectangle area.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

Reposition any of the 107 RAMs in `R0` (DEF `N`) only. None of the 16 wrapper masters declares `SYMMETRY` in LEF. The generic `hard_macros` entry in `closure-geometry.json` does not relax the `R0` rule.

`dla_core_clk` runs at 5.000 ns and `dla_csb_clk` at 3.700 ns with an asynchronous clock-group exclusion between them. SDC sets 30 ps input transitions on all inputs, 1.0 fF loads on all outputs, and 0 ns port delays on DBB AXI signals (`dla_core_clk`), CSB and interrupt signals (`dla_csb_clk`), and reset, test, and RAM power-bus inputs (both clocks). Memory wrappers expose signal pins on `metal3` and `metal4`, supply pins on `metal7`, and clock-to-Q tables on every read output. Keep all 107 immutable macro instances and masters intact (their locations, keepouts, rows, and PDN are tunable), and preserve simultaneous same-address read/write behavior.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 1.10 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within 108.75 µm horizontally and 2.8 µm vertically, measured as the gaps between their boxes. The same tap must meet both limits.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `nvdla-small-area` (`nvdla-small`, `area`) with `make submit`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. It may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Submit a clean route with `make submit` and confirm acceptance with `make status`. Keep a backup of your best `routed.odb` and reserve space for a final checkpoint.

Compare outer die footprint while preserving pin edges and ordering. Recheck timing, power delivery and routing after each resize. Before the deadline, confirm your smallest legal route is the latest accepted checkpoint.
