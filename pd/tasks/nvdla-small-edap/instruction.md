Balance silicon area, energy per completed layer, and `dla_core_clk` period (`FC_PRIMARY_PERIOD_PS`) for minimal EDAP on Nangate45 `NV_nvdla` (`/workspace/nvdla-small`), holding `dla_csb_clk` steady at 3,700 ps.

Compact the sprawling 8,626.57 × 8,955.80 µm die independently on grid preserving edge sequence across all 538 ports, and cluster the 107 `R0` RAMs around the 64 INT8 MACs to slash wire capacitance without inducing routing hotspots. Update rows, keepouts, and PDN straps, closing timing, DRC, and DMA replay in `routed.odb`.

---

# NVDLA Small Inference Engine

The Nangate45 `NV_nvdla` mapped netlist implements the small inference configuration with 64 INT8 MACs across 402,345 instances (402,238 standard cells, including 89,020 flip-flops, and 107 dual-port memory macros) and 502,407 signal nets on an 8,626.57 × 8,955.80 µm die with 538 signal pins. The 107 macros span 16 wrapper masters: 64 `RAMPDP_256X64_GL_M2_D2` convolution-buffer banks, 16 `RAMDP_16X64_GL_M1_E2`, 8 `RAMPDP_128X18_GL_M2_D2`, 4 `RAMDP_8X66_GL_M1_E2`, 2 each of `RAMDP_128X6_GL_M2_E2`, `RAMDP_16X16_GL_M1_E2`, and `RAMDP_16X66_GL_M1_E2`, and 1 each of 9 auxiliary FIFO and accumulator masters. A host configures layers over the CSB bus, the engine streams tensors across the DBB AXI interface, and `dla_intr` signals completion.

Work in `/workspace/nvdla-small`. The mapped top is `NV_nvdla` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize EDAP, the product of energy per work unit, `dla_core_clk` period and outer die rectangle area. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 5000 ps. Dynamic energy uses nominal replay activity. Leakage energy scales by submitted period divided by nominal period unless a secondary clock stays fixed, in which case leakage uses the nominal duration. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one. Divide total replay energy in pJ by the completed work count. Each unit is one completed layer workload.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Preserve pad edges, pad order and corner slots on designs with an I/O ring. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy.

## Implementation Rules

Reposition any of the 107 RAMs in `R0` (DEF `N`) only. None of the 16 wrapper masters declares `SYMMETRY` in LEF.

`dla_core_clk` runs at 5.000 ns (5,000 ps nominal) and `dla_csb_clk` stays at 3.700 ns with an asynchronous clock-group exclusion between them. SDC sets 30 ps input transitions on all inputs, 1.0 fF loads on all outputs, and 0 ns port delays on DBB AXI signals (`dla_core_clk`), CSB and interrupt signals (`dla_csb_clk`), and reset, test, and RAM power-bus inputs (both clocks). Memory wrappers expose M7/M8 interface layers, M9 supply contacts, and clock-to-Q tables on 913 read outputs. Keep all 107 immutable macro instances and masters intact (their locations, keepouts, rows, and PDN are tunable), and preserve simultaneous same-address read/write behavior.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

If the seed has placed `CORE_WELLTAP` cells, retain welltap coverage. Every active core cell must lie within the seed-derived distance of a tap, measured as the larger of the horizontal and vertical gaps between their boxes.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Use the rail's highest routed PDN layer or higher for new supply pins. The immediately lower layer qualifies if the top level is at least 3, the rail uses the lower layer and it lies above the followpins. Each box must reach within 5 µm of the perimeter or span at least half the die width or height, except on or above the top PDN layer for an I/O ring. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). Record your candidate for `nvdla-small-edap` (`nvdla-small`, `edap`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root (OpenDB, up to 4 GiB). Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest accepted checkpoint goes to signoff. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check remaining time with `sandbox-timer remaining` (or UTC with `date -u`). The EDAP gain is `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)`, weighting area, energy and frequency `1:1:1`. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Compare `E * T * A` across runs using workload energy per unit, primary period and die area. Before the deadline, confirm that your best legal route and matching period are the latest accepted checkpoint.
