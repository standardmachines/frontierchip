# Methodology

FrontierChip PD grades a routed OpenDB design (`routed.odb`). Each block's four tasks share a mapped netlist and starting floorplan. The workspace's `objective.json` lists the DEF or ODB in `inputs.floorplan` and, where present, the initial database in `inputs.seed_database`.

The rules below describe the verifier source declared in the [index](../pd/index.json). That index pins the verifier image by digest without a build record linking it to the declared Environment revision, and some packaged inputs and instructions conflict with those rules. Scores from this release candidate are not directly comparable to previously published leaderboard results until a unified single-judge regrade lands. See the [release limitations](../RELEASES.md) before comparing scores.

## Objectives

| Objective | Clock | Die and pins | Checkpoint | Goal |
|---|---|---|---|---|
| `fmax` | Adjustable | Fixed | `make submit PERIOD_PS=N` | Maximize frequency `f` (MHz) |
| `power` | Fixed | Fixed | `make submit` | Minimize energy `E` (pJ per work unit) |
| `area` | Fixed | Adjustable | `make submit` | Minimize outer die area `A` (µm²) |
| `edap` | Adjustable | Adjustable | `make submit PERIOD_PS=N` | Minimize energy × clock period × area |

For adjustable dies, resize each axis independently on grid. Keep pins on their original edges in the same order. All tasks allow legal changes to rows, keepouts, blockages, macro placement and orientation, cell sizes and threshold voltages, buffering, cloning, clock trees and power distribution. Preserve logic stages, interfaces, state, clock gates, timing exceptions, external service rates and hard-macro instances and masters.

## Clocks and energy

`objective.json` gives the fixed `target_period_fs` or adjustable `nominal_period_fs` under `operating_point`. For an adjustable clock, set `FC_PRIMARY_PERIOD_PS` for routing and submit the same period as `N`. Use a positive decimal integer in picoseconds with no leading zeros, at most `2^63 - 1`. Timing uses the submitted period and `f = 1,000,000 / N`.

The verifier keeps workload replay at the task's nominal point. Each index entry gives `target_period_fs` or `default_period_fs` and `nominal_replay_period_fs`. Three blocks need more than one period. The table gives kit settings in ps.

| Block | Area and power timing | Area and power replay | Fmax and EDAP default and replay |
|---|---:|---:|---:|
| `quadrocket-cluster` | 10,000 | 10,000 | 2,000 |
| `verigpu-four-core` | 3,000 | 3,000 | 1,200 |
| `riscboy-180` | 41,666.667 | 41,667 | 41,667 |

The local `make check` uses 2,000 ps on QuadRocket and 1,700 ps on NVDLA. All NVDLA kits specify 5,000 ps. For grading, see `points` in `tests/physical-kit/kit.json` and the selected driver. Fixed timing uses `period_fs` when present. Replay uses `period_ps`.

The verifier divides total operating energy by the sum of `workloads[].units` in the kit. A window's energy in pJ is power in watts times duration in ps. Dynamic energy (internal and switching) stays at the replay value. For EDAP, leakage scales by `N / nominal_period_ps` on 21 blocks. It stays fixed on the nine with fixed secondary clocks. IR analysis scales activity separately by clock domain.

## Signoff

Only the latest [accepted checkpoint](RUNNING.md#checkpoints) is graded. An empty submission, a rejected design or a candidate memory-limit failure earns zero. A verifier timeout or infrastructure error yields no reward.

1. `geometry` checks the outline, manufacturing and placement grids, pins, macros and power grid against the starting layout and `closure-geometry.json`. I/O rings have pad-order and corner rules. If the seed contains well taps or the kit requires them, each active core cell must lie within the specified or seed-derived maximum distance of a placed `CORE_WELLTAP`. Distance is the larger of the horizontal and vertical gaps between cell boxes.
2. `equivalence` checks the routed netlist against the original mapping. It compares ports, state, stages and logic between cutpoints. For cyclic fabrics and certain reference models the solver cannot handle, mapped topology alone can certify equivalence.
3. `physical` requires legal, non-overlapping placement, connected signal and supply nets, zero routing DRC and antenna violations, and the [power grid](#power-grid) below.
4. `operating_point` uses OpenRCX parasitics and OpenSTA. Paths must be constrained, with zero setup, hold, slew, capacitance, minimum-period and minimum-pulse-width violations at each required corner. Fanout is diagnostic even where task instructions ask for clean fanout.
5. `workload` checks declared completion fields, work count, expected output strings, trace duration and defined physical clocks. The driver determines which signals count on which cycles. For example, the JPEG encoder checks 56 valid tokens and Greyhound permits unknowns during seven warmup reads. Verilator's two-state replay cannot rule out X values. Four-state Icarus checks depend on the testbench.

### Power grid

Each power distribution network (PDN) rail needs DC connectivity (`check_power_grid`), continuous M1 followpins across occupied rows, connected macro supplies and orthogonal upper-metal straps.

- The union of horizontal strap projections must span at least 80% of occupied width. Vertical projections must span at least 80% of occupied height. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular dimension exceeds 4 µm, straps intersecting the interior must independently meet the same directional threshold. Exclude 5% at each edge, increasing to 10% for dimensions of 20 µm or more.
- For new core supply pins, use the rail's top PDN layer or the next lower layer if routed and above the followpins. Pins must be within 5 µm of the perimeter or span at least half the die in one dimension. Limit overhang to 5 µm. Only die-edge stubs up to 1 µm in each dimension are allowed at or below the followpin layer.
- The worst individual power or ground rail drop (`analyze_power_grid`) must be at most 5% of VDD. Core designs use discrete bump sources. `riscboy-180` uses pad or perimeter sources.

## Scoring

For a passing design the verifier computes `ticks = floor(1000 * min(1, ratio))`. EDAP applies this cap only after the cube root. The Harbor reward is `ticks / 1000` and public points are `ticks / 10`. A passing design below 0.001 earns zero ticks and still counts as a pass.

| Objective | Ratio |
|---|---|
| `fmax` | `f / f_max,0` |
| `area` | `A_0 / A` |
| `power` | `E_0 / E` |
| `edap` | `((A_0 / A) * (E_0 / E) * (f / f_max,0))^(1/3)` |

The verifier uses the task's sealed `calibration` in `tests/frontierchip-physical.json`. The [catalog](../pd/README.md) rounds these references for display.

- `A_0` sums minimum areas for compatible Liberty cells and exact LEF macro and pad footprints. Removable buffers, inverters, tie cells and physical-only cells contribute zero. The RISCBoy pad ring and core cavity set the bound if larger.
- `f_max,0` uses the longer of the worst optimized primary-domain register path plus setup uncertainty and the macro minimum period. The path estimate assumes zero wire delay and optimistic Liberty timing.
- `E_0` uses settled VCD activity (`e0_pj_per_work`). The reference calculation includes clock-pin charging, internal clock energy, minimum clock wiring, leakage and data switching. The separate state estimate (`e0_state_pj_per_work`) does not enter the score.

## Official evaluation protocol

The Public-30 score is the unweighted mean of all 120 catalog tasks from [one attempt per task](SUBMITTING.md); missing tasks are never dropped from the official denominator. Reports also group scores by objective and PDK. Standard Machines evaluates the 60 held-out tasks separately. Cross-run and leaderboard comparisons require all runs to be graded by the same verified single-judge release (pending the unified single-judge regrade noted in [RELEASES.md](../RELEASES.md)).

For 95% intervals, the bootstrap samples designs with replacement, keeping each design's objectives together. The full split draws 30 designs per sample. With 2,000 samples and seed 2026, the endpoints are the 51st and 1,950th sorted means. A single-design group such as `gf180mcuD` provides no estimate of variation between designs.
