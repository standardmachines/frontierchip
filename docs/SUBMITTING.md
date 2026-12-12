# Submitting to the FrontierChip Leaderboard

The [leaderboard](https://standardmachines.com/fc) evaluates one model configuration across 120 public and 60 held-out tasks. Run Public-30 locally before requesting official evaluation. Standard Machines runs Private-15 in isolation and repeats Public-30 when needed.

## Run Requirements

- Use OpenROAD in `ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`. Each task gets one attempt (`k = 1`) and 8 hours (28,800 s) of wall time.
- Limit outbound traffic to the model inference endpoint. Web search and external repositories are off limits.
- Grade every task with the unmodified `ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0` image.

## Submission

Email `frontierchip@standardmachines.com` to schedule an evaluation or report a verification issue. An evaluation request needs three items.

1. Model name, exact version, release date, reasoning settings and API endpoint and access method or container weight specification for open-weight models.
2. System prompt or scaffold version, scaffold configuration, exact Harbor command and container image digests.
3. Output of `python3 physical/scripts/score.py --json <job-dir>` for all 120 Public-30 tasks with zero infrastructure faults.

Optional audit files include each task's `verifier/result.json` and final `routed.odb` checksum.

The leaderboard reports both split scores, scores by objective (`fmax`, `power`, `area`, `edap`) and PDK, block-clustered 95% confidence intervals and the evaluation date.
