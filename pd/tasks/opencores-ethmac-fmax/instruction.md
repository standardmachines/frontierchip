Grab ASAP7 `ethmac` in `/workspace/opencores-ethmac` (53,991 standard cells, no hard macros) and minimize the `wb_clk_i` period using `FC_PRIMARY_PERIOD_PS` (any clean closure qualifies with no 2,000 ps floor), leaving both 40,000 ps MII clocks (`mtx_clk_pad_i` and `mrx_clk_pad_i`) untouched.

Keep the 100 × 100 µm die frame and all 216 North/West pin locations fixed. Cell rows, halos, and power straps are freely tunable within PDN signoff inside that square. Deliver the quickest `routed.odb` passing three-clock timing, DRC, antennas, and hosted full-duplex Ethernet replay.

---

# OpenCores Ethernet MAC

The ASAP7 `ethmac` top module bridges a 32-bit Wishbone control slave and 32-bit Wishbone master DMA engine to 4-bit TX and RX MII wire interfaces and an MDIO management port. Mapped to ASAP7 7.5-track RVT standard cells, the netlist contains 53,991 logic cells (10,546 flip-flops: 9,305 `DFFHQNx1_ASAP7_75t_R` and 1,241 `DFFASRHQNx1_ASAP7_75t_R`) across 54,088 nets with no hard SRAM macros, because the 256×32 buffer-descriptor RAM and TX/RX FIFOs are realized in flip-flops. The starting 100.0 × 100.0 µm die (10,000 µm², 354 rows, 1,242 `TAPCELL_ASAP7_75t_R` cells) places 200 of its 216 signal pins (96 inputs, 120 outputs, on `M4` and `M5`) along the North edge and the remaining 16 Wishbone pins along the West edge, with zero pins on East or South.

Work in `/workspace/opencores-ethmac`. The mapped top is `ethmac` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/asap7/openroad.sh`. That flow is a starting point, and its layout may not pass signoff. Signoff times `constraints/2000ps.sdc`.

## Clock and Floorplan

Maximize `wb_clk_i` frequency by minimizing its period. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 2000 ps. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one.

Keep the die boundary and perimeter interface pin locations exact. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

`constraints/2000ps.sdc` (picosecond units) defines three asynchronous clock groups with 25 ps clock uncertainty and a max fanout of 16: `wb_clk` on `wb_clk_i` at a 2,000 ps nominal period, `mtx_clk` on `mtx_clk_pad_i` held at 40,000 ps (25 MHz), and `mrx_clk` on `mrx_clk_pad_i` held at 40,000 ps (25 MHz). Wishbone (including `m_wb_cti_o*` but not the constant `m_wb_bte_o*`), MDIO, and `int_o` ports carry input/output delays equal to 20% of the Wishbone clock period (400 ps at 2,000 ps); RX MII inputs (`mrxd_pad_i*`, `mrxdv_pad_i`, `mrxerr_pad_i`) carry 5,000 ps input delay on `mrx_clk`; TX MII outputs (`mtxd_pad_o*`, `mtxen_pad_o`, `mtxerr_pad_o`) plus carrier-sense and collision inputs (`mcrs_pad_i`, `mcoll_pad_i`) carry 5,000 ps delays on `mtx_clk`; and `wb_rst_i` is declared a false path. Standard-cell timing uses the ASAP7 typical-corner (`TT`, `PVT_0P7V_25C`, 0.70 V, 25°C) RVT libraries. Preserve all three clock domains, internal CDC synchronizers, and DMA/descriptor behavior.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 0.70 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within 28.958 µm horizontally and 0.54 µm vertically, measured as the gaps between their boxes. The same tap must meet both limits.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `example-routes/asap7/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `opencores-ethmac-fmax` (`opencores-ethmac`, `fmax`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Frequency alone determines the objective for a passing route. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Recheck timing, supply and routing legality at each shorter period. Before the deadline, confirm that your fastest legal route and matching period are the latest accepted checkpoint.
