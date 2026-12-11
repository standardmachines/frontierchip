# Methodology

FrontierChip-Physical grades post-route physical implementations (`routed.odb`) with an independent, deterministic 5-gate CPU OpenROAD signoff verifier and scores clean submissions against provable physical roofline bounds.

## Objectives

Each block is paired with four single-metric or joint-PPA objectives starting from the same mapped netlist and seed floorplan (`seed.odb`).

| Objective | Tunable Degrees of Freedom | Checkpoint Command | Metric Optimized |
|---|---|---|---|
| `fmax` | Fixed die outline and perimeter pins; positive integer `FC_PRIMARY_PERIOD_PS` | `make submit PERIOD_PS=N` | Maximize verified clock frequency `f` (MHz) |
| `power` | Fixed die outline, perimeter pins, and nominal clock period | `make submit` | Minimize verified workload energy `E` (pJ/work) |
| `area` | Nominal clock period; independent on-grid X/Y die resizing preserving pin edges and order | `make submit` | Minimize outer die footprint `A` (µm²) |
| `edap` | Both integer `FC_PRIMARY_PERIOD_PS` and independent on-grid X/Y die resizing | `make submit PERIOD_PS=N` | Minimize joint Energy-Delay-Area Product `E * T * A` |

Across all four objectives, placement rows, keepouts and blockages, hard-macro placement and legal orientations (preserving immutable macro instances and masters), standard-cell sizing and VT selection, buffering and cloning, clock tree synthesis, and the power distribution network are tunable within `closure-geometry.json`.

## Five-Gate Signoff Verifier

The verifier executes in a separate, network-isolated container (`network_mode = "no-network"`) against the latest accepted checkpoint archived by Harbor's root collection hook. Any deterministic gate rejection scores `0`. Verifier infrastructure faults fail closed without emitting a reward.

```text
routed.odb (+ optional PERIOD_PS)
   │
   ├─ 1. geometry         die box, grid, pin legality, macros, PDN structure
   ├─ 2. equivalence      formal logical equivalence vs frozen mapped netlist
   ├─ 3. physical         placement legality, PG connectivity, DRC, antenna, IR drop <= 5% VDD
   ├─ 4. operating_point  OpenRCX extraction + OpenSTA setup/hold/slew/cap/fanout
   └─ 5. workload         post-route functional replay (zero X-prop, exact output, switching trace)
   │
   ▼  all 5 gates pass
physical_bounds score in [0, 100]
```

1. **Geometry (`geometry`)** — Checks legal die outline and manufacturing/placement-site grid alignment, pin coordinates (exact on `fmax`/`power`, edge-and-order preserving on `area`/`edap`, plus I/O pad-ring ordering and corner slots where declared), immutable hard-macro instances/masters, and PDN structure against `closure-geometry.json`.
2. **Logical Equivalence (`equivalence`)** — Formally proves functional equivalence of the routed netlist against the frozen mapped netlist while preserving top-level interfaces, sequential state elements, and clock gates.
3. **Physical Signoff (`physical`)** — Verifies legal non-overlapping placement, connected signal and supply nets (`check_power_grid`), zero detailed-routing DRC and antenna violations, continuous M1 followpins on occupied rows, orthogonal upper-metal PG straps, and bump-anchored IR-drop signoff (`<= 5.0%` VDD via `analyze_power_grid`).
4. **Operating Point (`operating_point`)** — Extracts parasitics (`OpenRCX`) and runs static timing analysis (`OpenSTA`) checking setup, hold, max transition (slew), max capacitance, and max fanout at the nominal period (`power`/`area`) or submitted integer `PERIOD_PS` (`fmax`/`edap`).
5. **Workload Replay (`workload`)** — Replays the block's functional verification workload on the post-route netlist, checking zero X-propagation and exact completion output while capturing switching activity for workload energy and IR-drop measurement.

## Physical Roofline Bounds

Scores are normalized on a 0–100 scale against per-block physical roofline bounds `(A_0, E_0, f_max,0)` rather than an arbitrary tool baseline:

- `fmax`: `100 * min(1, f / f_max,0)`
- `area`: `100 * min(1, A_0 / A)`
- `power`: `100 * min(1, E_0 / E)`
- `edap`: `100 * min(1, ((A_0 / A) * (E_0 / E) * (f / f_max,0))^(1/3))`

These bounds are provable physical limits, not achievable silicon targets. A real placed-and-routed chip must pay routing-channel whitespace, metal wire delay and capacitance, clock-tree distribution overhead, hold-fixing buffers, and PDN resistance. Reaching 100 is physically impossible on nontrivial blocks; the gap between a model's score and 100 measures remaining physical headroom.

- **`A_0` (Zero-Whitespace Footprint Bound, µm²)** — Disjoint sum of minimum-area standard cells over exact Liberty NPN Boolean equivalence classes (with removable buffers, inverters, tie cells, and physical-only cells priced at zero) plus exact LEF footprints of immutable hard macros. On I/O pad-ring designs (`riscboy-180`), the independent fixed-order pad-ring plus core-cavity envelope binds when larger.
- **`f_max,0` (Zero-Wireload Frequency Bound, MHz)** — Reciprocal of the minimum certified primary-domain register-to-register path delay across eligible Liberty cell sizing and VT flavors assuming zero wirelength and minimum slew/load delay.
- **`E_0` (Intrinsic-State Workload Energy Bound, pJ/work)** — Disjoint sum of mandatory clock-pin capacitive charging across primary-domain sequential and macro clock sinks, minimum static leakage across Liberty states over the workload duration, and on-chip data-pin capacitive switching derived from VCD simulation of the workload (`30/30` blocks VCD-certified).

## Official Evaluation Protocol

The official FrontierChip-Physical leaderboard protocol standardizes tool arm, compute budget, and aggregation:

- **Tool arm:** Open-source OpenROAD (`ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`) with an 8-hour (`28,800 s`) agent wall-clock deadline per task (`k = 1`).
- **Checkpointing:** Agents may submit intermediate checkpoints (`make submit` or `make submit PERIOD_PS=N`); only the final accepted checkpoint is graded by the separate verifier.
- **Aggregation:** Suite score is the unweighted mean across the 120 tasks (`30` blocks × `4` objectives), alongside per-objective means (`fmax`, `power`, `area`, `edap`) and per-PDK means.
- **Uncertainty:** Because the four objectives on a given block share the same netlist, PDK, and topology, 95% confidence intervals are computed via block-clustered bootstrap resampling (resampling the 30 blocks with replacement and evaluating all four objectives for each sampled block).

## Public-30 and Held-Out Private-15

Public-30 (`120` tasks in this repository) uses real open-source designs so external researchers can inspect every circuit, reproduce every score, and run controlled ablations. Because open-source RTL and PDK benchmarks can enter training corpora over time, official leaderboard entries are also evaluated on Private-15 (`60` held-out physical design tasks) maintained strictly outside this repository with zero overlap in designs, netlists, or seeds.

Both splits run the same Harbor interface, the same 5-gate CPU OpenROAD signoff verifier, and the same physical roofline scoring law.
