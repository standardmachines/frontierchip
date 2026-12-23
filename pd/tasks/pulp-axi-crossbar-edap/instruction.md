Jointly minimize die footprint, AXI4 burst energy, and `clk_i` period (`FC_PRIMARY_PERIOD_PS`) for lowest EDAP on macro-free Nangate45 `axi_bc12` (`/workspace/pulp-axi-crossbar`).

Scale the 1,000 × 1,000 µm rectangle along X and Y independently without disturbing edge order across all 4,648 signal pins, balancing compact packing of the 50k `MUX2_X1` crossbar cells and `CUT_ALL_AX` register slices against severe routing congestion and buffer bloat. Re-lay rows, halos, and a legal PDN before signing off timing and DRC in a `routed.odb` that passes hosted replay of all 156 AXI4 transactions.

---

# PULP AXI4 Crossbar

The Nangate45 top module `axi_bc12` wraps PULP's `axi_xbar` configured for six 64-bit AXI4 initiators (`s_*`) and eight 64-bit targets (`m_*`) with `CUT_ALL_AX` channel register slices enabled. The flattened netlist comprises 124,320 standard cells across 163,985 nets with no hard macros, heavily dominated by 50,694 `MUX2_X1` cells (over 40% of the design) and 37,477 sequential elements (37,476 `DFFR_X1` flip-flops). The initial 1000.0 × 1000.0 µm die (1,000,000 µm², 699 placement rows, 4,202 `TAPCELL_X1` cells) assigns 4,648 signal pins (2,188 inputs, 2,460 outputs on `metal5` and `metal6`) by role: three initiators on West (975 pins), three initiators plus `clk_i` and `rst_ni` on South (977 pins), four targets on East (1,348 pins), and four targets on North (1,348 pins).

Work in `/workspace/pulp-axi-crossbar`. The mapped top is `axi_bc12` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff.

## Clock and Floorplan

Minimize EDAP, the product of energy per work unit, `clk_i` period and outer die rectangle area. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 10000 ps. Dynamic energy uses nominal replay activity. Leakage energy scales by submitted period divided by nominal period unless a secondary clock stays fixed, in which case leakage uses the nominal duration. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one. Divide total replay energy in pJ by the completed work count. Each unit is one completed AXI4 burst transfer.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

`constraints.sdc` clocks `clk_i` at 10.000 ns (10,000 ps nominal) with I/O delays that follow the submitted period: inputs carry 5% max and 1% min (0.50 and 0.10 ns at nominal), outputs carry 5% max and -1% min (0.50 and -0.10 ns at nominal), all non-clock inputs use a `BUF_X1/Z` driving cell, and all outputs drive 3.898 fF. Preserve the `CUT_ALL_AX` register-slice configuration, target address map, independent ready/valid handshakes across all five AXI4 channels (`AW`, `W`, `B`, `AR`, `R`), and the declared perimeter pin contract.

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

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay and workload energy are measured only after submission. Estimate energy locally and do not hold back a checkpoint for replay. Record your candidate for `pulp-axi-crossbar-edap` (`pulp-axi-crossbar`, `edap`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. The EDAP score uses per-axis capping at `1.0`: `(min(1, A_0/A) * min(1, E_0/E) * min(1, f/f_max,0))^(1/3)`, weighting area, energy and frequency `1:1:1`, where `A_0`, `E_0` and `f_max,0` are the design's reference values. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Compare `E * T * A` across runs using estimated energy per unit, primary period and die area. This is a proxy: an axis already at its reference value earns no more credit, and the leakage part of `E_0` scales with period exactly as measured leakage does. Before the deadline, confirm that your best legal route and matching period are the latest accepted checkpoint.
