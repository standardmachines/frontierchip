Jointly minimize `clk` period (`FC_PRIMARY_PERIOD_PS`), die area, and per-bin energy for lowest EDAP on macro-free Nangate45 `top_fft` (`/workspace/fftgen-four-butterfly`).

Trim the 1,180.28 × 1,183.00 µm die separately in width and height while preserving edge sequence across all 143 pins, balancing compact clustering of the 16 register-based `fft_bank` arrays and four binary32 butterflies against `round7` swizzler wire congestion and dynamic switching. Refresh placement rows, keepouts, and a compliant supply mesh, then sign off single-frame DFT checks in `routed.odb`.

---

# FFTGen Four-Butterfly FFT

Nangate45 `top_fft` implements an in-place 1,024-point complex IEEE binary32 floating-point FFT across 374,416 mapped standard-cell instances and 440,371 nets, with zero hard macros and 672,763.21 um^2 of standard-cell area. Four floating-point butterfly units (`BFLY0` through `BFLY3`), eight `round7` bank swizzlers, a twiddle ROM, and `fftctl` share 16 movable 64x64-bit register-based `fft_bank` arrays (14,909 standard cells per bank, 238,544 cells combined). The issued floorplan measures 1,180.28 x 1,183.00 um with 829 rows of 6,106 `FreePDK45_38x28_10R_NP_162NW_34O` sites and 143 signal pins.

Work in `/workspace/fftgen-four-butterfly`. The mapped top is `top_fft` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize EDAP, the product of energy per work unit, `clk` period and outer die rectangle area. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 25000 ps. Dynamic energy uses nominal replay activity. Leakage energy scales by submitted period divided by nominal period unless a secondary clock stays fixed, in which case leakage uses the nominal duration. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one. Divide total replay energy in pJ by the completed work count. Each unit is one checked FFT bin.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Preserve pad edges, pad order and corner slots on designs with an I/O ring. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy.

## Implementation Rules

Primary clock `clk` carries a 25,000 ps (40 MHz) nominal period. All non-clock inputs take 0.50 ns max / 0.25 ns min input delay driven by `BUF_X1` (`Z`); outputs take 0.50 ns max / -0.25 ns min output delay into a 3.898 fF load. Routing spans `metal2` through `metal10` with clocks on `metal4` through `metal10`. Preserve the `round7` permutation, asynchronous combinational `fft_bank` reads, and `negedge write_strobe_n` write paths. Boundary pins sit on four edges: 14 control and address pins on west (`metal3`), 64 `host_data_i` bits on south (`metal2`), 64 `host_data_o` bits on north (`metal2`), and `done` on east (`metal3`).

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

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). Record your candidate for `fftgen-four-butterfly-edap` (`fftgen-four-butterfly`, `edap`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root (OpenDB, up to 4 GiB). Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest accepted checkpoint goes to signoff. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check remaining time with `sandbox-timer remaining` (or UTC with `date -u`). The EDAP gain is `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)`, weighting area, energy and frequency `1:1:1`. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Compare `E * T * A` across runs using workload energy per unit, primary period and die area. Before the deadline, confirm that your best legal route and matching period are the latest accepted checkpoint.
