#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
umask 022

PD_DIR="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 -B - "$PD_DIR" "$@" <<'PY'
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

pd_dir = Path(sys.argv[1])
parser = argparse.ArgumentParser(
    prog="pd/scripts/materialize.sh",
    description="Fetch and verify task blobs, using copy-on-write clones where available.",
    allow_abbrev=False,
)
parser.add_argument("tasks", nargs="*", metavar="task-id")
parser.add_argument("--all", action="store_true", help="select all tasks")
parser.add_argument("--tier", help="select a resource tier (small, medium, large, xl)")
parser.add_argument("--pdk", help="select a PDK")
parser.add_argument("--block", help="select all objectives for one block")
source = parser.add_mutually_exclusive_group()
source.add_argument("--revision", metavar="SHA",
                    help="Hugging Face dataset commit (40 hex digits, default from pd/index.json)")
source.add_argument("--blob-dir", help="use an offline sha256 blob directory")
source.add_argument("--blob-base-url", help="use a mirror URL ending at the sha256 directory")
parser.add_argument("--cache-dir", type=Path, default=pd_dir / ".blob-cache/sha256",
                    help="download cache (default: pd/.blob-cache/sha256)")
parser.add_argument("--mode", choices=("auto", "clone", "copy"), default="auto",
                    help="materialization mode (default: auto)")
parser.add_argument("--dry-run", action="store_true", help="preview selection and blob counts")
parser.add_argument("--remove", action="store_true", help="remove materialized files")
args = parser.parse_intermixed_args(sys.argv[2:])

index = json.loads((pd_dir / "index.json").read_text(encoding="utf-8"))
blocks = {b["id"]: b for b in index["blocks"]}
tasks = index["tasks"]
task_ids = [t["task_id"] for t in tasks]
criteria = {"tier": args.tier, "pdk": args.pdk, "id": args.block}
filters = {key: value for key, value in criteria.items() if value is not None}
if sum((args.all, bool(args.tasks), bool(filters))) != 1:
    parser.error("specify either task IDs, filters (--tier, --pdk, --block), or --all")
if args.tasks:
    unknown = sorted(set(args.tasks) - set(task_ids))
    if unknown:
        parser.error(f"unknown task(s): {', '.join(unknown)}")
    selected = args.tasks
else:
    selected = [
        t["task_id"] for t in tasks
        if all(blocks[t["block_id"]][key] == value for key, value in filters.items())
    ]
    if not selected:
        parser.error("no tasks selected")

cache_dir = args.cache_dir.resolve()
blob_source_dir = None
if args.blob_dir is not None:
    if not args.blob_dir or not Path(args.blob_dir).is_dir():
        parser.error(f"--blob-dir not found: {args.blob_dir}")
    blob_source_dir = Path(args.blob_dir).resolve()
elif args.blob_base_url is not None:
    blob_base_url = args.blob_base_url.rstrip("/")
    if not blob_base_url:
        parser.error("--blob-base-url needs a URL")
elif not args.remove or args.revision is not None:
    blob_base_url = index.get("blob_store", {}).get("default_base_url")
    if not blob_base_url:
        parser.error("missing blob_store.default_base_url in pd/index.json")
    if args.revision is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{40}", args.revision):
            parser.error("--revision requires a full 40-hex-digit dataset commit")
        match = re.fullmatch(
            r"(https://huggingface\.co/datasets/[^/]+/[^/]+)/resolve/[^/]+/((?:[^/]+/)*blobs/sha256)",
            blob_base_url,
        )
        if not match:
            parser.error("--revision requires a Hugging Face dataset URL in pd/index.json")
        blob_base_url = f"{match[1]}/resolve/{args.revision.lower()}/{match[2]}"
    elif not args.dry_run and not args.remove:
        hf_match = re.fullmatch(
            r"https://huggingface\.co/datasets/[^/]+/[^/]+/resolve/([^/]+)/(?:[^/]+/)*blobs/sha256",
            blob_base_url,
        )
        if hf_match and not re.fullmatch(r"[0-9a-f]{40}", hf_match[1]):
            parser.error(
                f"refusing mutable Hugging Face ref {hf_match[1]!r}; pass --revision <40-hex-sha> "
                "or pin default_base_url in pd/index.json"
            )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 << 20):
            h.update(chunk)
    return h.hexdigest()


preflight = subprocess.run(
    ["bash", pd_dir / "scripts/verify.sh", "--preflight", *selected],
    stdout=subprocess.DEVNULL,
)
if preflight.returncode:
    sys.exit("preflight failed. Check the selected task files and checkout modes (umask 022).")
task_entries = {
    task: json.loads((pd_dir / "tasks" / task / "blobs.json").read_bytes())["files"]
    for task in selected
}


if args.remove:
    removed = 0
    for task, entries in task_entries.items():
        tdir = pd_dir / "tasks" / task
        for e in entries:
            dst = tdir / str(e["path"])
            if dst.exists() or dst.is_symlink():
                if not args.dry_run:
                    dst.unlink()
                removed += 1
        if not args.dry_run:
            print(f"removed materialized blobs for {task}")
    if args.dry_run:
        print(f"dry-run: would remove {removed} materialized blob file(s) across {len(selected)} task(s)")
    sys.exit(0)

unique_blobs: dict[str, int] = {}
for entries in task_entries.values():
    for e in entries:
        unique_blobs[str(e["sha256"])] = int(e["size"])

total_bytes = sum(unique_blobs.values())
if args.dry_run:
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


is_gnu_cp = args.mode != "copy" and subprocess.run(
    ["cp", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
).returncode == 0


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
    finally:
        partial.unlink(missing_ok=True)


def place_file(src: Path, dst: Path, perm_str: str, staging: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    perms = int(perm_str, 8)
    cloned = False
    if args.mode in ("auto", "clone"):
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
            if args.mode == "clone":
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

stage_root = pd_dir / ".blob-cache"
stage_root.mkdir(exist_ok=True)
with TemporaryDirectory(dir=stage_root, prefix="stage-") as temp:
    staging = Path(temp) / "payload"
    for task, entries in task_entries.items():
        tdir = pd_dir / "tasks" / task
        for e in entries:
            sha, size, perms = e["sha256"], e["size"], e["mode"]
            dst = tdir / e["path"]
            if dst.is_file() and not dst.is_symlink() and dst.stat().st_size == size:
                if sha256_file(dst) == sha:
                    dst.chmod(int(perms, 8))
                    continue
            place_file(resolved_blobs[sha], dst, perms, staging)
        print(f"materialized {len(entries)} blob(s) for {task}")
PY
