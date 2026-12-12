# Running FrontierChip PD

The [JPEG encoder](../README.md#try-one-task) checks setup without a model. Run host commands from the repository root. See the [release limitations](../RELEASES.md) before launch.

## Prerequisites

Use native Linux AMD64, Docker Engine, Buildx, [Compose 2.30+](https://docs.docker.com/reference/compose-file/services/#post_start), Python 3.12+ and [Harbor](https://harborframework.com). The reported smoke runs used Harbor 0.28.0. Compose starts the checkpoint service with `post_start`. Harbor must support task schema 1.4, per-command users, artifact collection and separate verification.

## Resources per container

Each `task.toml` requests the following limits. Each image build gets 15 minutes, the agent gets 8 hours and collection gets 10 minutes. The agent's Compose service also requests a 4,096-process limit. Enforcement depends on the runner.

| Tier | Designs | Standard cells | Macros | CPUs | RAM | Disk | Verifier |
|---|---:|---:|---:|---:|---:|---:|---:|
| `small` | 3 | 53k–56k | 0–6 | 4 | 16 GiB | 64 GiB | 2 h |
| `medium` | 13 | 49k–250k | 0–20 | 8 | 32 GiB | 128 GiB | 3 h |
| `large` | 8 | 62k–446k | 0–62 | 16 | 64 GiB | 192 GiB | 4 h |
| `xl` | 6 | 402k–766k | 0–261 | 16 | 128 GiB | 256 GiB | 5 h |

## Download tasks

`materialize.sh` downloads design files from [Hugging Face](https://huggingface.co/datasets/standardmachines/frontierchip-physical), checks their sizes and SHA-256 hashes and caches them in `pd/.blob-cache/sha256/`. The 120 tasks share 6.94 GB of files. Task directories use copy-on-write where available. Full copies take another 48.53 GB, excluding images and run outputs.

```sh
./pd/scripts/materialize.sh --dry-run --tier small
./pd/scripts/materialize.sh opencores-jpeg-encoder-edap tpu8x8-area
./pd/scripts/materialize.sh --tier small
./pd/scripts/materialize.sh --pdk ihp-sg13g2
./pd/scripts/materialize.sh --block tpu8x8
./pd/scripts/materialize.sh --all
```

To remove downloaded files from task directories, run `./pd/scripts/materialize.sh --remove --all`.

### Reproducible downloads

The default dataset URL follows `main`. Hashes fix which bytes the loader accepts, but availability can change. For repeat runs, retain a mirror or use `--revision` with a full 40-digit hexadecimal dataset commit. Choose one source per command. Relative `--blob-dir` and `--cache-dir` paths start in the caller's directory. A mirror stores each file under its 64-digit SHA-256 hash.

```sh
./pd/scripts/materialize.sh --revision "${DATASET_COMMIT:?Set DATASET_COMMIT}" --tier small
./pd/scripts/materialize.sh --blob-dir /mnt/mirror/blobs/sha256 opencores-jpeg-encoder-edap
./pd/scripts/materialize.sh --blob-base-url https://mirror.example.org/fc-blobs/sha256 --tier small
```

For offline builds, preload the Linux AMD64 base images pinned by digest in the [index](../pd/index.json). Each supplied Dockerfile adds task-specific files.

### Full verification

`verify.sh --all` checks shared files and task seals but allows a task with no downloaded files. Explicit IDs require all files for each named task. After materializing all tasks, run both checks.

```sh
./pd/scripts/verify.sh --all
python3 - <<'PY'
import json
import subprocess
from pathlib import Path

tasks = json.loads(Path("pd/index.json").read_text())["tasks"]
subprocess.run(["./pd/scripts/verify.sh", *(t["task_id"] for t in tasks)], check=True)
PY
```

## Operator smoke checks

After materialization, operators can test offline collection and grading with `scripts/smoke.py`. Use the same virtual environment as `harbor==0.28.0`, preload the pinned base images and run Docker with `overlay2` on XFS with project quotas. These quotas limit the writable container layer. Bound host mounts separately.

```sh
task=opencores-jpeg-encoder-edap
python scripts/smoke.py "$task" jobs/nop
python scripts/smoke.py "$task" jobs/pass --route /path/to/routed.odb --period-ps 1000
```

Both roles run offline. The first check requires a judged no-submission zero. The second adds only `solution/` to a temporary task copy and submits a known passing route. Use the route's actual period for Fmax and EDAP. Omit `--period-ps` for area and power.

Each output directory must be new. Keep it private because it can contain logs and design files. Success writes `receipt.json` there. These checks do not establish image provenance or inference traffic restrictions.

## Run a model

Set `AGENT` to the Harbor agent name and `MODEL` to the provider/model ID. This example uses `OPENAI_API_KEY` from the host. For another provider, change both occurrences of the key name. Keep command lines and job files containing secrets private.

```sh
task=opencores-jpeg-encoder-edap
./pd/scripts/materialize.sh "$task"
./pd/scripts/verify.sh "$task"
harbor run --config "pd/tasks/$task/job.json" \
  --path "pd/tasks/$task" \
  --agent "${AGENT:?Set AGENT}" --model "${MODEL:?Set MODEL}" \
  --ae OPENAI_API_KEY="${OPENAI_API_KEY:?Set OPENAI_API_KEY}"
```

The supplied agent Compose file leaves outbound destinations unrestricted. Apply the [evaluation network policy](SUBMITTING.md#run-requirements) on the host or VM before launch.

## Checkpoints

Inside the issued workspace, `make route` runs the supplied flow and `make check` runs the public workload. Write `routed.odb` in the project root. Use the [objective's submit command](METHODOLOGY.md#objectives) before time expires. Multiple checkpoints count as one attempt. Collection stops the service and selects the last committed archive, even if a previous design scored better in local checks.

- A regular, nonempty ODB can be at most 4 GiB. Each gzip archive can be at most 512 MiB, including the submitted clock period where applicable.
- The shared transfer limit is 1,792 MiB for up to 50,000 checkpoints. It includes history, a second copy of the newest archive and 256 bytes per entry. For checkpoint number `n`, the remaining compressed budget in bytes is `min(536870912, floor((1879048192 - prior_archive_bytes - 256*n) / 2))`. A size refusal leaves the previous selection intact.
- Save the accepted sequence, period if applicable and archive SHA-256. Run `make status` after submission, especially after any error or lost reply. The service can commit before the acknowledgment fails. The packaged command shows the sequence and archive hash, or reports no checkpoint. It omits the period and remaining budget.

## Scoring results

Pass one or more Harbor job directories to `score.py`. Replace `jobs/my-run` with your job directory.

```sh
python3 pd/scripts/score.py jobs/my-run
python3 pd/scripts/score.py --json --strict jobs/my-run > summary.json
```

Reports include the mean score, pass rate, results by objective and PDK, and [95% intervals](METHODOLOGY.md#official-evaluation-protocol). Every scored trial requires a direct Harbor trial root (`config.json`, `result.json`, `verifier/design-result.json`, and `verifier/reward.json` with no symlinks or reward conflicts); candidate-controlled subtrees (`agent/`, `user-agent/`, `artifacts/`) are never searched. Invalid evidence, duplicate trials, unknown or unresolved IDs and empty inputs exit 2. With `--strict`, any infrastructure errors, duplicates, unknown tasks, invalid or unresolved trials, or missing catalog tasks exit 2 and suppress aggregate means. The [submission check](SUBMITTING.md#submission) additionally validates the run manifest over all 120 catalog tasks.
