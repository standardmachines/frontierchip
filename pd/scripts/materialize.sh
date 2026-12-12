#!/usr/bin/env bash
# Hydrate content-addressed binary blobs listed in tasks/<task>/blobs.json from
# HuggingFace Datasets (or a local mirror via --blob-dir / --blob-base-url),
# verify every SHA-256 digest, and materialize files via copy-on-write clones
# with zero symlinks so Docker BuildKit contexts build cleanly.
#
# Usage:
#   pd/scripts/materialize.sh [OPTIONS] [<task-id> ...]
#
# Relative --blob-dir and --cache-dir paths start at the caller's working directory.
#
# Options:
#   --all                     Select all 120 tasks
#   --tier <small|medium|large|xl>  Select all tasks in a resource tier
#   --pdk <pdk>               Select all tasks for one PDK
#   --block <block-id>        Select all 4 objectives for one block
#   --blob-dir <path>         Hydrate offline from a local sha256 blob directory
#   --blob-base-url <url>     Override remote blob base URL (default: HuggingFace)
#   --cache-dir <path>        Local download cache (default: pd/.blob-cache/sha256)
#   --mode <auto|clone|copy>  Materialization mode (default: auto)
#   --dry-run                 Print selected tasks and blob counts without writing
#   --remove                  Remove materialized blob files from selected tasks
#   -h, --help                Show this help text
set -euo pipefail
export LC_ALL=C

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PD_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
umask 022

DEFAULT_BASE_URL="https://huggingface.co/datasets/standardmachines/frontierchip-physical/resolve/main/blobs/sha256"
blob_dir=""
blob_base_url="$DEFAULT_BASE_URL"
cache_dir="$PD_DIR/.blob-cache/sha256"
mode="auto"
remove=false
dry_run=false
select_all=false
filter_tier=""
filter_pdk=""
filter_block=""
explicit_tasks=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --all) select_all=true; shift ;;
    --tier) filter_tier="${2:?--tier needs a value}"; shift 2 ;;
    --tier=*) filter_tier="${1#--tier=}"; shift ;;
    --pdk) filter_pdk="${2:?--pdk needs a value}"; shift 2 ;;
    --pdk=*) filter_pdk="${1#--pdk=}"; shift ;;
    --block) filter_block="${2:?--block needs a value}"; shift 2 ;;
    --block=*) filter_block="${1#--block=}"; shift ;;
    --blob-dir) blob_dir="${2:?--blob-dir needs a value}"; shift 2 ;;
    --blob-dir=*) blob_dir="${1#--blob-dir=}"; shift ;;
    --blob-base-url) blob_base_url="${2:?--blob-base-url needs a value}"; shift 2 ;;
    --blob-base-url=*) blob_base_url="${1#--blob-base-url=}"; shift ;;
    --cache-dir) cache_dir="${2:?--cache-dir needs a value}"; shift 2 ;;
    --cache-dir=*) cache_dir="${1#--cache-dir=}"; shift ;;
    --mode) mode="${2:?--mode needs a value}"; shift 2 ;;
    --mode=*) mode="${1#--mode=}"; shift ;;
    --dry-run) dry_run=true; shift ;;
    --remove) remove=true; shift ;;
    -h|--help)
      sed -n '2,/^[^#]/{s/^# \{0,1\}//p;}' "$0"
      exit 0
      ;;
    -*) echo "error: unknown option: $1" >&2; exit 2 ;;
    *) explicit_tasks+=("$1"); shift ;;
  esac
done

case "$mode" in
  auto|clone|copy) ;;
  *) echo "error: unknown mode: $mode (expected auto, clone, or copy)" >&2; exit 2 ;;
esac

# Resolve task selection via index.json
selected_tasks=()
while IFS= read -r tid; do
  [ -n "$tid" ] && selected_tasks+=("$tid")
done < <(python3 -B - "$PD_DIR/index.json" "$select_all" "$filter_tier" "$filter_pdk" "$filter_block" ${explicit_tasks[@]+"${explicit_tasks[@]}"} <<'PY'
import json, sys
from pathlib import Path

index_path = Path(sys.argv[1])
select_all = sys.argv[2] == "true"
f_tier = sys.argv[3]
f_pdk = sys.argv[4]
f_block = sys.argv[5]
explicit = sys.argv[6:]

doc = json.loads(index_path.read_text(encoding="utf-8"))
blocks = {b["id"]: b for b in doc["blocks"]}
tasks = doc["tasks"]
task_ids = [t["task_id"] for t in tasks]
task_set = set(task_ids)

has_filter = bool(f_tier or f_pdk or f_block)
if select_all and (explicit or has_filter):
    sys.stderr.write("error: --all cannot be combined with explicit task IDs or filters\n")
    sys.exit(2)
if not select_all and not explicit and not has_filter:
    sys.stderr.write("error: specify one or more task IDs, --tier, --pdk, --block, or --all\n")
    sys.exit(2)

if explicit:
    unknown = sorted(set(explicit) - task_set)
    if unknown:
        sys.stderr.write(f"error: unknown task(s): {', '.join(unknown)}\n")
        sys.exit(1)
    chosen = explicit
elif select_all:
    chosen = task_ids
else:
    chosen = []
    for t in tasks:
        b = blocks[t["block_id"]]
        if f_tier and b["tier"] != f_tier:
            continue
        if f_pdk and b["pdk"] != f_pdk:
            continue
        if f_block and b["id"] != f_block:
            continue
        chosen.append(t["task_id"])
    if not chosen:
        sys.stderr.write("error: filter matched zero tasks\n")
        sys.exit(1)

for tid in chosen:
    print(tid)
PY
)

if [ "${#selected_tasks[@]}" -eq 0 ]; then
  echo "error: no tasks selected" >&2
  exit 1
fi

python3 -B - \
  "$PD_DIR" \
  "$blob_dir" \
  "$blob_base_url" \
  "$cache_dir" \
  "$mode" \
  "$remove" \
  "$dry_run" \
  "${selected_tasks[@]}" <<'PY'
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

pd_dir = Path(sys.argv[1]).resolve()
blob_dir_arg = sys.argv[2]
blob_base_url = sys.argv[3].rstrip("/")
cache_dir = Path(sys.argv[4]).resolve()
mode = sys.argv[5]
remove = sys.argv[6] == "true"
dry_run = sys.argv[7] == "true"
selected = sys.argv[8:]

blob_source_dir = Path(blob_dir_arg).resolve() if blob_dir_arg else None
if blob_source_dir is not None and not blob_source_dir.is_dir():
    sys.stderr.write(f"error: --blob-dir not found: {blob_source_dir}\n")
    sys.exit(1)

# Detect GNU cp (--reflink=always) vs BSD/macOS cp (-c)
is_gnu_cp = subprocess.run(["cp", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 << 20):
            h.update(chunk)
    return h.hexdigest()


def load_blobs(task: str) -> list[dict[str, object]]:
    bpath = pd_dir / "tasks" / task / "blobs.json"
    if not bpath.is_file():
        return []
    doc = json.loads(bpath.read_text(encoding="utf-8"))
    entries = doc.get("files", [])
    for e in entries:
        rel = str(e["path"])
        if rel.startswith("/") or ".." in Path(rel).parts:
            raise ValueError(f"unsafe blob path in {bpath}: {rel!r}")
    return entries


if remove:
    removed = 0
    for task in selected:
        tdir = pd_dir / "tasks" / task
        for e in load_blobs(task):
            dst = tdir / str(e["path"])
            if dst.exists() or dst.is_symlink():
                if not dry_run:
                    dst.unlink()
                removed += 1
        if not dry_run:
            print(f"removed materialized blobs for {task}")
    if dry_run:
        print(f"dry-run: would remove {removed} materialized blob file(s) across {len(selected)} task(s)")
    sys.exit(0)

# Collect unique required blobs across selected tasks
unique_blobs: dict[str, int] = {}
task_entries: dict[str, list[dict[str, object]]] = {}
for task in selected:
    entries = load_blobs(task)
    task_entries[task] = entries
    for e in entries:
        unique_blobs[str(e["sha256"])] = int(e["size"])

total_bytes = sum(unique_blobs.values())
if dry_run:
    src_desc = str(blob_source_dir) if blob_source_dir else blob_base_url
    print(
        f"dry-run: {len(selected)} task(s), {len(unique_blobs)} unique blob(s), "
        f"{total_bytes / 1e6:.1f} MB from {src_desc}"
    )
    for task in selected[:10]:
        print(f"  - {task} ({len(task_entries[task])} blob refs)")
    if len(selected) > 10:
        print(f"  ... and {len(selected) - 10} more task(s)")
    sys.exit(0)


def ensure_blob(sha: str, expected_size: int) -> Path:
    if blob_source_dir is not None:
        src = blob_source_dir / sha
        if not src.is_file() or src.is_symlink():
            raise FileNotFoundError(f"missing local blob {src}")
        if src.stat().st_size != expected_size or sha256_file(src) != sha:
            raise ValueError(f"SHA-256 or size mismatch in local blob {src}")
        return src

    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / sha
    if cached.is_file() and not cached.is_symlink():
        if cached.stat().st_size == expected_size and sha256_file(cached) == sha:
            return cached
        cached.unlink()

    url = f"{blob_base_url}/{sha}"
    partial = cache_dir / f".{sha}.partial.{os.getpid()}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "frontierchip-materialize/1.0"})
        h = hashlib.sha256()
        written = 0
        with urllib.request.urlopen(req, timeout=180) as resp, partial.open("wb") as out:
            while chunk := resp.read(2 << 20):
                out.write(chunk)
                h.update(chunk)
                written += len(chunk)
        got = h.hexdigest()
        if written != expected_size or got != sha:
            raise ValueError(
                f"downloaded blob {url} failed verification "
                f"(size {written} vs {expected_size}, sha {got[:16]} vs {sha[:16]})"
            )
        partial.chmod(0o644)
        partial.replace(cached)
        return cached
    except Exception:
        partial.unlink(missing_ok=True)
        raise


def place_file(src: Path, dst: Path, perm_str: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    staging = dst.parent / f".{dst.name}.partial.{os.getpid()}"
    staging.unlink(missing_ok=True)
    perms = int(perm_str, 8)
    cloned = False
    if mode in ("auto", "clone"):
        cmd = (
            ["cp", "--preserve=timestamps", "--reflink=always", str(src), str(staging)]
            if is_gnu_cp
            else ["cp", "-p", "-c", str(src), str(staging)]
        )
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0:
            cloned = True
        else:
            staging.unlink(missing_ok=True)
            if mode == "clone":
                raise RuntimeError(f"copy-on-write clone failed for {dst}; retry with --mode copy")
    if not cloned:
        shutil.copyfile(src, staging)
    staging.chmod(perms)
    staging.replace(dst)


resolved_blobs: dict[str, Path] = {}
for idx, (sha, size) in enumerate(sorted(unique_blobs.items()), 1):
    resolved_blobs[sha] = ensure_blob(sha, size)
    if idx % 25 == 0 or idx == len(unique_blobs):
        print(f"verified {idx}/{len(unique_blobs)} unique blob(s)", flush=True)

for task in selected:
    tdir = pd_dir / "tasks" / task
    entries = task_entries[task]
    for e in entries:
        sha = str(e["sha256"])
        size = int(e["size"])
        perms = str(e.get("mode", "0644"))
        dst = tdir / str(e["path"])
        if dst.is_file() and not dst.is_symlink() and dst.stat().st_size == size:
            if sha256_file(dst) == sha:
                dst.chmod(int(perms, 8))
                continue
        place_file(resolved_blobs[sha], dst, perms)
    print(f"materialized {len(entries)} blob(s) for {task}")
PY
