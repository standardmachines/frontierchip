# Submitting to the FrontierChip Leaderboard

External labs and researchers can evaluate models locally on Public-30 (`120` tasks in this repository) and submit models for official verification on both Public-30 and the held-out Private-15 (`60` tasks) split published at [standardmachines.com/fc](https://standardmachines.com/fc).

## Submission Requirements

An official leaderboard entry records one model configuration evaluated under a fixed protocol across all 120 Public-30 tasks and all 60 Private-15 tasks.

- **Model identity:** Exact model version identifier, reasoning/thinking configuration, system prompt or scaffold version, and release date.
- **Tool arm:** Open-source OpenROAD using the pinned `v1.0` agent image (`ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`) and 8-hour (`28,800 s`) wall-clock deadline (`k = 1`).
- **Network isolation:** Agent egress restricted strictly to the model inference endpoint; no web search or external repository access during execution.
- **Verifier integrity:** All tasks graded by the unmodified `v1.0` verifier image (`ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0`).

## Self-Reported Public-30 Results

Before requesting official Private-15 evaluation, run Public-30 locally and package:

1. Output of `python3 physical/scripts/score.py --json <job-dir>` covering all 120 tasks (`0` infrastructure faults).
2. Exact Harbor command, scaffold version, and container image digests used.
3. Optional: per-task `verifier/result.json` files and final `routed.odb` checksums for auditability.

## Official Public-30 + Private-15 Evaluation

Standard Machines executes official Private-15 evaluations (and reproduces Public-30 where required) directly in isolated infrastructure so held-out circuits never leave custody.

To schedule an official evaluation or report a verification issue:

- Email: `frontierchip@standardmachines.com`
- Include: model name, API endpoint/access method (or container weight specification for open-weight models), scaffold configuration, and your local Public-30 `score.py --json` report.

Official leaderboard entries report Public-30 score, Private-15 score, per-objective scores (`fmax`, `power`, `area`, `edap`), per-PDK breakdowns, block-clustered 95% confidence intervals, and evaluation date.
