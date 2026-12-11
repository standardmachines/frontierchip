# Running FrontierChip-Physical

FrontierChip-Physical tasks execute under stock [Harbor](https://harborframework.com) using Docker Engine and pinned `linux/amd64` container images.

## Prerequisites

- Native Linux `amd64` host (OpenROAD and verifier containers target `linux/amd64`).
- Docker Engine with Compose v2.17+ (`docker compose version`) and Buildx.
- Python 3.11+ (`score.py` and `verify.sh` use only the Python standard library).
- Stock Harbor CLI (`harbor --version`).

## Hardware Tiers

Each block's `task.toml` declares container CPU, memory, storage, and verifier timeout limits scaled to its cell and macro count.

| Tier | Blocks | Scale | CPUs | RAM | Disk | Verifier Timeout |
|---|--:|---|--:|--:|--:|--:|
| `small` | 3 | 49k–56k cells, 0–8 macros | 4 | 16 GiB | 64 GiB | 7,200 s (2 h) |
| `medium` | 13 | 53k–250k cells, 0–62 macros | 8 | 32 GiB | 128 GiB | 10,800 s (3 h) |
| `large` | 8 | 261k–446k cells, 0–62 macros | 16 | 64 GiB | 192 GiB | 14,400 s (4 h) |
| `xl` | 6 | 402k–766k cells, up to 261 macros | 16 | 128 GiB | 256 GiB | 18,000 s (5 h) |

## Hydrating Task Blobs

Large binary artifacts (`seed.odb`, initial DEF, mapped netlists, PDK LEF/LIB/GDS views) are deduplicated by SHA-256 and hosted in the companion HuggingFace dataset:

```text
https://huggingface.co/datasets/standardmachines/frontierchip-physical
```

`physical/scripts/materialize.sh` downloads only the blobs required for the requested tasks, verifies every SHA-256 digest, caches them under `physical/.blob-cache/sha256/`, and populates each task directory using copy-on-write clones (`cp --reflink=always` on Linux XFS/Btrfs, `cp -c` on macOS APFS) with automatic copy fallback and zero symlinks.

```sh
# Materialize a single task
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap

# Materialize multiple tasks
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap tpu8x8-area

# Materialize by tier, PDK, block, or the full 120-task suite
./physical/scripts/materialize.sh --tier small
./physical/scripts/materialize.sh --pdk ihp-sg13g2
./physical/scripts/materialize.sh --block tpu8x8
./physical/scripts/materialize.sh --all

# Preview without downloading or writing files
./physical/scripts/materialize.sh --dry-run --tier small

# Remove materialized binary payloads from task directories
./physical/scripts/materialize.sh --remove --all
```

### Offline and Local Mirrors

Pass `--blob-dir <path>` to hydrate from a local directory containing `<64-hex>` blob files (no network access required), or `--blob-base-url <url>` to pull from an internal HTTP mirror:

```sh
./physical/scripts/materialize.sh --blob-dir /mnt/mirror/blobs/sha256 opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh --blob-base-url https://mirror.internal/fc-blobs/sha256 --tier small
```

## Container Images

Every task pins immutable `linux/amd64` container digests in `environment/Dockerfile`, `tests/Dockerfile`, and `physical/index.json`:

- Agent image: `ghcr.io/standardmachines/frontierchip-physical-agent:v1.0`
- Verifier image: `ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0`

Pre-pull both images once on each runner host to avoid per-task pull latency:

```sh
docker pull ghcr.io/standardmachines/frontierchip-physical-agent:v1.0
docker pull ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0
```

## Running with Harbor

Verify task integrity before running:

```sh
./physical/scripts/verify.sh opencores-jpeg-encoder-edap
```

Smoke-test the container build, checkpoint collection hook, and separate no-network verifier without an API key using Harbor's `nop` agent:

```sh
TASK_DIR="$PWD/physical/tasks/opencores-jpeg-encoder-edap"
harbor run \
  --config "$TASK_DIR/job.json" \
  --path "$TASK_DIR" \
  --agent nop
```

Run an agent under the official 8-hour protocol:

```sh
harbor run \
  --config "$TASK_DIR/job.json" \
  --path "$TASK_DIR" \
  --agent <agent> \
  --model <provider/model> \
  --allow-agent-host <api-host> \
  --ae <API_KEY_VAR>="$<API_KEY_VAR>"
```

`job.json` mounts `/logs/verifier` as an anonymous Docker volume so verifier artifacts remain isolated from the agent container. The separate verifier container enforces strict `network_mode: none` in `tests/docker-compose.yaml` on every Linux `amd64` kernel. For official leaderboard runs, restrict agent egress to the model inference endpoint via Harbor's `--allow-agent-host` (on kernels with `CONFIG_NFT_FIB_INET`) or host VM egress policy.

## Scoring Results

Run `physical/scripts/score.py` on a Harbor job directory to compute the overall 0–100 score, pass rate, per-objective breakdown, per-PDK breakdown, and block-clustered 95% confidence interval:

```sh
python3 physical/scripts/score.py jobs/<run-dir>
python3 physical/scripts/score.py --json jobs/<run-dir> > summary.json
```

Infrastructure faults (missing `reward.json`/`reward.txt` or non-candidate verifier errors) are surfaced explicitly rather than silently folded into zero scores.
