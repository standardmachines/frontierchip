# Running FrontierChip-Physical

Start with the [JPEG encoder](../README.md#try-one-task) to check the setup. Run all commands from the repository root.

## Prerequisites

Use native Linux AMD64 with Docker Engine, Buildx, [Compose 2.30+](https://docs.docker.com/reference/compose-file/services/#post_start), Python 3.12+ and [Harbor](https://harborframework.com). Compose starts the checkpoint service with `post_start`. The verification and scoring scripts use only the Python standard library.

## Resources per container

Each task's `task.toml` sets the limits. The agent gets 8 hours. The verifier has a separate time limit.

| Tier | Designs | Standard cells | Macros | CPUs | RAM | Disk | Verifier |
|---|---:|---:|---:|---:|---:|---:|---:|
| `small` | 3 | 53k–56k | 0–6 | 4 | 16 GiB | 64 GiB | 2 h |
| `medium` | 13 | 49k–250k | 0–20 | 8 | 32 GiB | 128 GiB | 3 h |
| `large` | 8 | 62k–446k | 0–62 | 16 | 64 GiB | 192 GiB | 4 h |
| `xl` | 6 | 402k–766k | 0–261 | 16 | 128 GiB | 256 GiB | 5 h |

## Download tasks

`materialize.sh` downloads design files from [Hugging Face](https://huggingface.co/datasets/standardmachines/frontierchip-physical), checks their SHA-256 hashes and caches them in `physical/.blob-cache/sha256/`. All 120 tasks share 6.94 GB of files. Task directories use copy-on-write where available. Full copies take another 48.53 GB, excluding images and run outputs.

```sh
./physical/scripts/materialize.sh --dry-run --tier small
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap tpu8x8-area
./physical/scripts/materialize.sh --tier small
./physical/scripts/materialize.sh --pdk ihp-sg13g2
./physical/scripts/materialize.sh --block tpu8x8
./physical/scripts/materialize.sh --all
```

To remove downloaded files from task directories, run `./physical/scripts/materialize.sh --remove --all`.

### Mirrors

An offline mirror stores each file under its 64-digit SHA-256 hash. Use `--blob-dir` for a local directory or `--blob-base-url` for an HTTP mirror.

```sh
./physical/scripts/materialize.sh --blob-dir /mnt/mirror/blobs/sha256 opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh --blob-base-url https://mirror.example.org/fc-blobs/sha256 --tier small
```

The agent and verifier Dockerfiles pin both images by digest. For offline runs, preload the exact Linux AMD64 images in [the task index](../physical/index.json).

## Run a model

Set `AGENT` and `MODEL` to the Harbor agent name and provider/model ID. Export the provider key on the host. This example uses `OPENAI_API_KEY`. For another provider, change both occurrences of the key name.

```sh
task=opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh "$task"
./physical/scripts/verify.sh "$task"
harbor run --config "physical/tasks/$task/job.json" \
  --path "physical/tasks/$task" \
  --agent "${AGENT:?Set AGENT}" --model "${MODEL:?Set MODEL}" \
  --ae OPENAI_API_KEY="${OPENAI_API_KEY:?Set OPENAI_API_KEY}"
```

For [official runs](SUBMITTING.md), restrict agent traffic to the inference endpoint on the host or VM. The verifier runs offline. Its logs are isolated from the agent.

## Scoring results

Pass one or more Harbor job directories to `score.py`. Replace `jobs/my-run` with your job directory.

```sh
python3 physical/scripts/score.py jobs/my-run
python3 physical/scripts/score.py --json --strict jobs/my-run > summary.json
```

The report gives the mean score, pass rate, results by objective and PDK, and a 95% confidence interval by design. It excludes infrastructure errors from the mean. `--strict` returns exit code 2 for those errors. A partial run can still succeed, so [check coverage](SUBMITTING.md#submission) before submitting.
