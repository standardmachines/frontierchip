Optimize GF180MCU-D `chip_top` (`/workspace/riscboy-180`, dual-Hazard3 console) for lowest EDAP across `clk_sys` (`FC_PRIMARY_PERIOD_PS`), outer die area, and energy per LCD pixel while keeping `dck` at 50 ns.

Resize the 3,932 × 5,122 µm pad-framed die along width and height independently so all 74 pads stay ordered on their original edges alongside the four corner slots. Inside the ring, pack or rotate the 30 SRAMs around the three `R0` marking blocks to shorten PPU/APU wiring without starving 9-track routing or IR drop, delivering verified `routed.odb`.

---

# RISCBoy-180 Game Console

Implement the full-chip GF180MCU-D `chip_top` console: 65,948 9-track 5V standard cells (`gf180mcu_fd_sc_mcu9t5v0`) plus 111 physical macro and I/O components (66,059 total instances, 66,279 nets) inside a 3,932 by 5,122 um die (`3,048 x 4,238 um` core, 3,694 row segments). Internal blocks comprise 30 SRAM macros (28x `gf180mcu_fd_ip_sram__sram512x8m8wm1` for 16 IRAM, 8 APU RAM, and 4 PPU scanline buffer banks; 2x `gf180mcu_fd_ip_sram__sram256x8m8wm1` for PPU palette RAM) and 3 marking blocks (`chip_id`, `name_plate`, `wafer_space_logo`), framed by a 74-pad I/O ring (53 `bi_t`, 3 `in_s`, 8 `dvdd`, 10 `dvss`: 20 East, 17 North, 17 South, 20 West) and 4 corner cells (`gf180mcu_fd_io__cor`).

Work in `/workspace/riscboy-180`. The mapped top is `chip_top` on `gf180mcuD`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize EDAP, the product of energy per work unit, `clk_sys` period and outer die rectangle area. Set `FC_PRIMARY_PERIOD_PS` before reading the SDC. Use a positive whole-number period in picoseconds (at most 19 decimal digits and 9223372036854775807 ps). Timing must close at the submitted period. There is no required minimum frequency or nominal threshold. The default and functional workload replay period is 41667 ps. Dynamic energy uses nominal replay activity. Leakage energy scales by submitted period divided by nominal period unless a secondary clock stays fixed, in which case leakage uses the nominal duration. For IR drop, multiply variable-domain activity by the nominal period divided by the submitted period. Fixed-only pins keep their activity. Pins in both domains use the larger of that ratio and one. Divide total replay energy in pJ by the completed work count. Each unit is one checked output pixel.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Preserve pad edges, pad order and corner slots on designs with an I/O ring. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy.

## Implementation Rules

The 30 SRAMs allow rotation and reflection. Keep the three marking blocks `chip_id`, `name_plate` and `wafer_space_logo` in `R0` (DEF `N`). Their LEF masters declare no `SYMMETRY`.

Preserve the four corner slots and the 74-pad I/O ring contract in `closure-geometry.json`, while keeping all 30 internal SRAM macro instances and masters (and three marking blocks) intact with tunable locations, rows, keepouts, and PDN inside the pad ring. Close `clk_sys` anchored at `i_chip_core.clkroot_sys_u.magic_clkroot_anchor_u/Z` (about 24 MHz nominal, `CLK_SYS_PERIOD`) alongside independent debug clock `dck` at `pad_DCK/PAD` (50 ns / 20 MHz). Whenever `CLK_SYS_PERIOD` changes, `clk_sys`-domain I/O delays (`GPIO` 0.50x, `AUDIO` 0.65x, `LCD_DAT`/`LCD_DC` 0.70x, `LCD_CLK` 0.20x), the `dck`-to-`clk_sys` CDC `set_max_delay` (`2.0x CLK_SYS_PERIOD`), and external async SRAM `0.50x`/`1.5x` period terms scale proportionally alongside the constant 25 ns SRAM access time and 2.5 ns WE-to-address margin, while `dck` (`DIO` 0.50x 50 ns) stays nominal. Honor `magic_falsepath_anchor_u/Z` and `LCD_BL` false paths and hold-false-pathed CDC bounds.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

If the seed has placed `CORE_WELLTAP` cells, retain welltap coverage. Every active core cell must lie within the seed-derived distance of a tap, measured as the larger of the horizontal and vertical gaps between their boxes.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Use the rail's highest routed PDN layer or higher for new supply pins. The immediately lower layer qualifies if the top level is at least 3, the rail uses the lower layer and it lies above the followpins. Each box must reach within 5 µm of the perimeter or span at least half the die width or height, except on or above the top PDN layer for an I/O ring. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses pad or perimeter sources. When a rail's supply pin records match the template, each pin box on its highest routed layer supplies a target at its center. The target snaps to the nearest point on that rail's metal on that layer within the box, if present. With no matching boxes, each die edge is divided into `max(2, ceil(edge length / 100 µm))` equal segments. Their midpoints snap to the nearest metal on the rail's highest routed layer, which may lie far inside the die. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). Record your candidate for `riscboy-180-edap` (`riscboy-180`, `edap`) with `make submit PERIOD_PS=N`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root (OpenDB, up to 4 GiB). Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest accepted checkpoint goes to signoff. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence, period, and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check remaining time with `sandbox-timer remaining` (or UTC with `date -u`). The EDAP gain is `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)`, weighting area, energy and frequency `1:1:1`. There is no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early. After setup and hold close, run `make submit PERIOD_PS=N` with the verified positive whole-number period in picoseconds. Confirm acceptance with `make status` and keep a backup of `routed.odb` with its period. Reserve space for a final checkpoint.

Compare `E * T * A` across runs using workload energy per unit, primary period and die area. Before the deadline, confirm that your best legal route and matching period are the latest accepted checkpoint.
