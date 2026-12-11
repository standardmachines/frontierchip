# Releases

## v1.0.0

Initial public release of FrontierChip-Physical.

- 30 open-source hardware designs spanning 5 open PDKs (`gf180mcuD`, `sky130hd`, `ihp-sg13g2`, `nangate45`, `asap7`) and 7 architectural domains, from 48,879 to 766,264 mapped instances and up to 261 hard macros.
- 120 Harbor tasks (`30` blocks × `4` objectives: `fmax`, `power`, `area`, `edap`) with pinned container images and independent 5-gate CPU OpenROAD signoff verification.
- Certified physical roofline bounds (`a0`, `e0`, `fmax0`) sealed into every task's verifier configuration (`tests/frontierchip-physical.json`).
- Content-addressed binary blob store hosted on HuggingFace Datasets (`standardmachines/frontierchip-physical`) hydrated on demand by `physical/scripts/materialize.sh`.
- Zero-dependency scoring CLI (`physical/scripts/score.py`) implementing official 0–100 ratio-to-bound scoring, per-objective and per-PDK breakdowns, and block-clustered 95% confidence intervals.
