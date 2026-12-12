# Submit FrontierChip PD results

An official Public-30 result covers all 120 tasks with one model configuration. The [current candidate](../RELEASES.md) is for exploratory runs. Local validation cannot establish that a run followed the evaluation protocol.

## Run requirements

- Allow one 8-hour attempt per task. Record the attempt when it starts. Multiple [checkpoints](RUNNING.md#checkpoints) in that attempt are allowed. Keep setup checks separate.
- Use the [verified tasks](RUNNING.md#full-verification), supplied Dockerfiles and pinned OpenROAD agent and verifier bases unchanged. Retain the repository and dataset revisions, package and judge IDs, platform, base digests, built image IDs and tool versions.
- Restrict agent traffic to the inference endpoint on the host or VM. Web search and external repositories are off limits. Verify the separate verifier runs offline and the agent cannot access its workspace, results volume or host job directory.
- Record the effective network policy, mount sources and permissions, CPU, memory, storage, process limits and timeouts. Verify that agent work runs as `agent`, the checkpoint service as `routed-custodian` and collection as root. Retain redacted records.

## Submission

Keep a run manifest in `run.json`. This example shows one of the 120 required entries. Use the Harbor trial's `result.json` fields `config.agent.name`, `config.agent.model_name` and `id`. Copy `submission_digest` from `verifier/design-result.json`. Use JSON `null` when a handoff rejection omits it.

```json
{
  "run_id": "public-1",
  "model_config": {"agent": "example-agent", "model_name": "provider/model"},
  "attempts": [
    {
      "task_id": "tpu8x8-area",
      "attempt_id": "0eef73fe-e974-456a-9053-05825b04e535",
      "submission_digest": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    }
  ]
}
```

Run the submission check on the original Harbor job directories.

```sh
python3 pd/scripts/score.py --official run.json --json jobs/my-run > summary.json
```

The check requires one judged trial per indexed task, a consistent configuration, matching verifier identities, verdicts, gates and rewards, and zero infrastructure errors. Missing, duplicate or conflicting trials and infrastructure failures return exit code 2 and suppress the aggregate score.

A successful check sets `official` to `true` with `validation_scope` set to `submission_evidence_only`. This validates the submitted records. Release readiness and run conditions still require operator review, including any settings in `config.agent.env` that the scorer excludes from comparison.

A regrade can replace an infrastructure failure only for the same attempt and handoff. Retain both records separately.

For an official evaluation, email [frontierchip@standardmachines.com](mailto:frontierchip@standardmachines.com) the manifest, successful JSON report and the following details. Remove credentials from all material.

1. Model name, version, release date, reasoning settings and API access method or open-weight container specification.
2. System prompt or scaffold version, configuration, redacted Harbor command, release revisions and image digests.

For verification questions, include the task and attempt IDs, verifier design result and SHA-256 of `routed.odb` when available.

Standard Machines reconciles attempts with operator records and may repeat the public run. The [evaluation protocol](METHODOLOGY.md#official-evaluation-protocol) covers public and held-out scores.
