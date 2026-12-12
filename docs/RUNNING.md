# Running FrontierChip-Physical

[Harbor](https://harborframework.com) runs each task in pinned `linux/amd64` containers.

## Prerequisites

- Native Linux `amd64` host.
- Docker Engine with Buildx and Compose v2.17+ (`docker compose version`).
- Python 3.11+ for `score.py` and `verify.sh`. Both use the standard library.
- Stock Harbor CLI (`harbor --version`).

## Hardware Tiers

Each `task.toml` sets the limits per container. Cell and macro counts overlap across tiers.

| Tier | Blocks | Standard Cells | Macros | CPUs | RAM | Disk | Verifier Timeout |
|---|--:|--:|--:|--:|--:|--:|--:|
| `small` | 3 | 53k–56k | 0–6 | 4 | 16 GiB | 64 GiB | 7,200 s (2 h) |
| `medium` | 13 | 49k–250k | 0–20 | 8 | 32 GiB | 128 GiB | 10,800 s (3 h) |
| `large` | 8 | 62k–446k | 0–62 | 16 | 64 GiB | 192 GiB | 14,400 s (4 h) |
| `xl` | 6 | 402k–766k | 0–261 | 16 | 128 GiB | 256 GiB | 18,000 s (5 h) |

## Task Files

`physical/scripts/materialize.sh` downloads only the selected tasks' `seed.odb`, initial DEF, mapped netlists and PDK views (LEF/LIB/GDS) from [Hugging Face](https://huggingface.co/datasets/standardmachines/frontierchip-physical). It verifies each SHA-256 digest and caches one copy per hash in `physical/.blob-cache/sha256/`.

Task directories use copy-on-write clones (`cp --reflink=always` on Linux XFS/Btrfs, `cp -c` on macOS APFS) or ordinary copies when cloning fails. The script never creates symlinks.

```sh
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap tpu8x8-area
./physical/scripts/materialize.sh --tier small
./physical/scripts/materialize.sh --pdk ihp-sg13g2
./physical/scripts/materialize.sh --block tpu8x8
./physical/scripts/materialize.sh --all

# Preview without downloading or writing files
./physical/scripts/materialize.sh --dry-run --tier small

# Remove materialized binary payloads from task directories
./physical/scripts/materialize.sh --remove --all
```

### Mirrors

`--blob-dir` reads files named by 64-digit hexadecimal hashes offline. `--blob-base-url` selects an HTTP mirror.

```sh
./physical/scripts/materialize.sh --blob-dir /mnt/mirror/blobs/sha256 opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh --blob-base-url https://mirror.internal/fc-blobs/sha256 --tier small
```

## Container Images

`environment/Dockerfile`, `tests/Dockerfile` and `physical/index.json` pin image digests. Pull both images once per host to reduce startup time.

```sh
docker pull ghcr.io/standardmachines/frontierchip-physical-agent:v1.0
docker pull ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0
```

## Running with Harbor

Verify the downloaded task first.

```sh
./physical/scripts/verify.sh opencores-jpeg-encoder-edap
```

Harbor's `nop` agent tests the container build, checkpoint collection and offline verifier without an API key.

```sh
TASK_DIR="$PWD/physical/tasks/opencores-jpeg-encoder-edap"
harbor run \
  --config "$TASK_DIR/job.json" \
  --path "$TASK_DIR" \
  --agent nop
```

For an 8-hour model run, replace the placeholders with the agent, model, API host and key variable.

```sh
harbor run \
  --config "$TASK_DIR/job.json" \
  --path "$TASK_DIR" \
  --agent <agent> \
  --model <provider/model> \
  --allow-agent-host <api-host> \
  --ae <API_KEY_VAR>="$<API_KEY_VAR>"
```

Official runs allow agent traffic only to the inference endpoint. Use `--allow-agent-host` on kernels with `CONFIG_NFT_FIB_INET` or enforce the restriction on the host VM.

`job.json` isolates verifier files by mounting an anonymous Docker volume at `/logs/verifier` in the agent container. `tests/docker-compose.yaml` disables verifier networking (`network_mode: none`).

## Scoring Results

`score.py` reports the 0–100 mean, pass rate, scores by objective and PDK, and block-clustered 95% confidence interval. It reports infrastructure faults separately, including missing rewards and verifier errors unrelated to the submission.

```sh
python3 physical/scripts/score.py jobs/<run-dir>
python3 physical/scripts/score.py --json jobs/<run-dir> > summary.json
```
