Balance `clk` period (`FC_PRIMARY_PERIOD_PS`), outer die area, and energy per checked kernel result for lowest EDAP on Nangate45 `gpu_card` (`/workspace/verigpu-four-core`, four-core RISC-V GPU).

Trim the 828.81 × 828.81 µm borders along width and height independently preserving edge order on all 134 perimeter pins, and cluster the twelve `R0` banks around the round-robin `gpu_controller` arbiter to cut bank-to-core wirelength without congesting channels. Revise the eight soft halos, rows, and supply mesh, verifying timing, DRC, and 12-bank readbacks in `routed.odb`.

---

# VeriGPU Four-Core GPU

The Nangate45 `gpu_card` mapped netlist contains 73,425 instances (73,413 standard cells and 12 `small_mem` SRAM macros measuring 75.56 × 149.125 µm each) and 86,495 nets on an 828.81 × 828.81 µm die with 590 rows, 8 initial soft placement blockages, and 134 signal pins spread across all four edges on metal5 (west/east) and metal6 (south/north). Four RISC-V GPU cores with integer and floating-point pipelines share a round-robin memory arbiter (`gpu_controller`) accessing the twelve hard SRAM banks and four inferred banks, while a 32-bit host interface handles kernel loading, halt status, and result readback.

Work in `/workspace/verigpu-four-core`. The mapped top is `gpu_card` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize EDAP, the product of energy per work unit, `clk` period and outer die rectangle area. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 1200 ps. Dynamic energy uses nominal replay activity. Leakage energy scales by submitted period divided by nominal period unless a secondary clock stays fixed, in which case leakage uses the nominal duration. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one. Divide total replay energy in pJ by the completed work count. Each unit is one checked kernel result.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Preserve pad edges, pad order and corner slots on designs with an I/O ring. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy.

## Implementation Rules

The 12 `small_mem` banks may move. The LEF master declares no `SYMMETRY`. Place every bank in `R0` (DEF `N`), regardless of its orientation in an imported layout.

The issued SDC constrains `clk` with 0.24 ns (240 ps) input delay on `cpu_in_data`, `cpu_recv_instr`, and `rst` and 0.24 ns output delay on `cpu_out_ack`, `cpu_out_data`, `halt`, `out`, `outen`, and `outflen`. Preserve the acknowledged host protocol, round-robin arbitration order, SRAM read timing, the four inferred banks, and all twelve immutable `small_mem` macro instances and masters (their locations, soft blockages, rows, and PDN are tunable).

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

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). Record your candidate for `verigpu-four-core-edap` (`verigpu-four-core`, `edap`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root (OpenDB, up to 4 GiB). Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest accepted checkpoint goes to signoff. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check remaining time with `sandbox-timer remaining` (or UTC with `date -u`). The EDAP gain is `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)`, weighting area, energy and frequency `1:1:1`. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Compare `E * T * A` across runs using workload energy per unit, primary period and die area. Before the deadline, confirm that your best legal route and matching period are the latest accepted checkpoint.
