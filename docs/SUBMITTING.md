# Submit to the FrontierChip leaderboard

Run all 120 public tasks with one model configuration. Standard Machines runs the 60 held-out tasks separately and may repeat the public run.

## Run requirements

- Allow one attempt and 8 hours per task. Use OpenROAD in `ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`.
- Restrict outbound traffic to the model's inference endpoint. Web search and external repositories are off limits.
- Grade each task with the unmodified `ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0` image.

## Submission

Email [frontierchip@standardmachines.com](mailto:frontierchip@standardmachines.com) with the following details.

1. **Model.** Name, version, release date, reasoning settings and either the API endpoint and access method or the open-weight container specification. Never send credentials.
2. **Run.** System prompt or scaffold version, configuration, Harbor command with secrets removed and container image digests.
3. **Results.** Attach the [score report](RUNNING.md#scoring-results) as JSON. Check that `overall.judged` is 120 and `overall.infra_errors` is 0.

For verification questions, include the task ID and, if available, `verifier/design-result.json` and the SHA-256 hash of `routed.odb`.

The [leaderboard](https://standardmachines.com/fc) reports both splits, scores by objective and PDK, [95% confidence intervals](METHODOLOGY.md#official-evaluation-protocol) and the evaluation date.
