# Methodology

FrontierChip-Physical grades a routed design (`routed.odb`) against physical limits for its block. The four objectives share a mapped netlist and starting floorplan (`seed.odb`).

## Objectives

| Objective | Clock & Die Rules | Checkpoint Command | Goal |
|---|---|---|---|
| `fmax` | Fixed die & pins, adjustable clock | `make submit PERIOD_PS=N` | Maximize clock frequency `f` (MHz) |
| `power` | Fixed die, pins & nominal clock | `make submit` | Minimize workload energy `E` (pJ/work) |
| `area` | Nominal clock, adjustable die | `make submit` | Minimize outer die area `A` (µm²) |
| `edap` | Adjustable clock & die | `make submit PERIOD_PS=N` | Minimize energy × delay × area (`E * T * A`) |

For `fmax` and `edap`, the primary period (`FC_PRIMARY_PERIOD_PS`) must be a positive integer in picoseconds. For `area` and `edap`, resize X and Y independently on grid. Keep pins on their original edges in the same order.

All objectives allow changes within `closure-geometry.json` to rows, keepouts, blockages, macro placement and legal orientations, cell sizes and VT, buffering, cloning, clock trees and the power distribution network (PDN). Hard-macro instances and masters stay fixed.

## Five-Gate Signoff Verifier

Harbor's root collection hook archives the latest accepted checkpoint. A separate CPU OpenROAD verifier runs five deterministic checks without network access (`network_mode: none`). A rejection scores 0. Infrastructure faults produce no reward.

1. `geometry` checks the die outline, manufacturing and placement grids, pin rules, macro identities and PDN structure. Where specified, it also checks pad-ring order and corner slots.
2. `equivalence` proves the routed and frozen mapped netlists equivalent, preserving top-level interfaces, sequential state elements and clock gates.
3. `physical` requires legal, non-overlapping placement, connected signal and supply nets (`check_power_grid`), and zero routing DRC or antenna violations. Occupied rows need continuous M1 followpins and upper-metal power straps must be orthogonal. Bump-anchored IR drop must stay at or below 5% of VDD (`analyze_power_grid`).
4. `operating_point` extracts parasitics with OpenRCX. OpenSTA checks setup, hold, slew, capacitance and fanout at the nominal or submitted clock period.
5. `workload` replays the functional workload on the routed netlist. It requires exact completion output and zero X-propagation, and captures switching activity for energy and IR-drop measurements.

## Physical Roofline Bounds

Passing designs score from 0 to 100 using the block's certified bounds.

| Objective | Score |
|---|---|
| `fmax` | `100 * min(1, f / f_max,0)` |
| `area` | `100 * min(1, A_0 / A)` |
| `power` | `100 * min(1, E_0 / E)` |
| `edap` | `100 * min(1, ((A_0 / A) * (E_0 / E) * (f / f_max,0))^(1/3))` |

These ideal limits exclude routing space, wire delay and capacitance, clock distribution, hold buffers and PDN resistance. The gap to 100 includes unavoidable costs.

- `A_0` (µm²) sums minimum standard-cell areas by Liberty NPN Boolean equivalence class and exact LEF macro footprints. Removable buffers, inverters, tie cells and physical-only cells count as zero. For `riscboy-180`, the fixed-order pad ring and core cavity set the bound if larger.
- `f_max,0` (MHz) is the reciprocal of the minimum certified register-to-register delay in the primary clock domain across eligible Liberty sizes and VT options. It assumes zero wire length and minimum slew and load delay.
- `E_0` (pJ/work) sums mandatory clock-pin charging for primary-domain sequential and macro clock sinks, minimum leakage across Liberty states over the workload, and data-pin switching from workload VCD simulation. All 30 public blocks have VCD certification.

## Official Evaluation Protocol

Each task gets one attempt (`k = 1`) and 8 hours (28,800 s) of wall time in `ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`. Agents may submit intermediate checkpoints. Only the latest accepted one counts.

The Public-30 score is the unweighted mean of all 120 tasks. The leaderboard also reports means by objective and PDK. For 95% confidence intervals, the bootstrap samples 30 blocks with replacement, keeping each block's four objectives together because they share a netlist, PDK and topology.

## Public-30 and Held-Out Private-15

Public-30 designs are open for inspection, reproduction and controlled experiments. To test for training contamination, Standard Machines also evaluates 60 held-out Private-15 tasks. The splits share no designs, netlists or seeds. Both use the same Harbor interface, verifier and scoring rules.
