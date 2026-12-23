Open `/workspace/opentitan-otbn` for OpenTitan's Nangate45 `otbn` bignum engine and minimize the `clk_i` period via integer `FC_PRIMARY_PERIOD_PS`, banking any signoff-clean period early without treating 10,000 ps as a threshold. Hold entropy clock `clk_edn_i` at 10 ns and OTP clock `clk_otp_i` at 41.666 ns.

Outer 1,300 × 1,300 µm dimensions and 2,181 boundary ports stay locked. Re-seat or legally rotate the ten immutable `fakeram45_2048x39` DMEM/IMEM banks, revise rows with halos, and design an IR-drop-clean PDN. Hand off your fastest clean `routed.odb` that passes hosted 256-bit bignum replay.

---

# OpenTitan Big Number Accelerator (OTBN)

The Nangate45 `otbn` coprocessor combines 162,698 mapped standard cells (including 21,769 flip-flops, 16,582 of them `DFF_X1`, and 19,005 `MUX2_X1` muxes) with ten `fakeram45_2048x39` SRAM macros (each 206.91 × 219.80 µm, 162,708 total instances across 186,815 nets) inside a 1300.0 × 1300.0 µm die (1,690,000 µm², 913 rows before SRAM cuts). Initially, eight SRAMs form the 256-bit ECC-protected data memory (`u_dmem`), with five lanes along the West column at x = 60 µm and three lanes on the lower East column at x = 1030 µm, plus two instruction-memory banks (`u_imem`) above them at x = 1030 µm, leaving a 763 µm central logic corridor. The perimeter holds 2,181 signal pins (1,958 inputs, 223 outputs on `metal5`/`metal6`): 1,074 on South (`kmac_data_i/o`, `keymgr_key_i`), 402 on North (`clk_i`, all three resets, `tl_i`, `keymgr_key_i`, `otbn_otp_key_i`), 400 on East (`keymgr_key_i`, `kmac`), and 305 on West (`keymgr_key_i`, `tl_o`, `tl_i`, `edn_rnd_i/o`, `edn_urnd_i/o`, `clk_edn_i`, `clk_otp_i`, `intr_done_o`).

Work in `/workspace/opentitan-otbn`. The mapped top is `otbn` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`. That flow is a starting point, and its layout may not pass signoff.

## Clock and Floorplan

Maximize `clk_i` frequency by minimizing its period. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 10000 ps. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one.

Keep the die boundary and perimeter interface pin locations exact. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy. `signoff-rules.md` lists the remaining signoff conditions on pins, macros, routing, supplies, logic and timing, with this design's numeric limits.

## Implementation Rules

`constraints.sdc` defines three asynchronous clock domains: primary `clk_i` at the submitted period (10,000 ps nominal), entropy service `clk_edn_i` held at 10 ns, and OTP key service `clk_otp_i` held at 41.666 ns. I/O budgets on `clk_i` follow the submitted period: 5% max and 1% min on inputs, 5% max and -1% min on outputs. The two fixed domains keep 0.50 ns max and 0.10 ns min on inputs and 0.50 ns max and -0.10 ns min on outputs, which `clk_i` also has at nominal, with `BUF_X1/Z` driving all non-clock inputs and a 3.898 fF load on all outputs. Keep all ten immutable `fakeram45_2048x39` macro instances, masters, and memory configurations intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), along with the 32×256-bit register file and TileLink/EDN/OTP handshakes.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF rules. Timing is checked at one corner only (typical, 1.10 V, 25 °C), and signoff does not run device-level LVS, foundry DRC decks, or noise and crosstalk analysis.

Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within 133.45 µm horizontally and 2.8 µm vertically, measured as the gaps between their boxes. The same tap must meet both limits.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Put new supply pins on the rail's highest routed layer. The layer directly below also qualifies if the top layer is at least the third routing layer, the rail has wires on the lower layer and it lies above the followpins. No pin or via pad of a rail may sit above the rail's highest routed wire, or IR-drop signoff fails. Each pin box must reach within 5 µm of the perimeter or span at least half the die width or height. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD. Save `routed.odb` before you run `extract_parasitics`, and never call `write_db` after it in the same OpenROAD session. Extraction can strip metal patches from the open database, and a layout saved after it can have thousands of new DRC violations. To keep editing, start a new OpenROAD process and load the saved file.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). The workspace contains no workload stimulus, so functional replay is checked only after submission. Do not hold back a checkpoint for it. Record your candidate for `opentitan-otbn-fmax` (`opentitan-otbn`, `fmax`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root as a nonempty regular OpenDB file, not a symlink. Do not change it during upload. Together with the submitted period file, it may be up to 4 GiB. Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest checkpoint accepted by the deadline goes to signoff. Acceptance is recorded after the file is compressed, so leave time for that. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check UTC with `date -u` to track remaining time. Frequency alone determines the objective for a passing route. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Recheck timing, supply and routing legality at each shorter period. Before the deadline, confirm that your fastest legal route and matching period are the latest accepted checkpoint.
