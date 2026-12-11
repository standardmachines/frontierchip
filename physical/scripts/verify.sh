#!/usr/bin/env bash
# Verify FrontierChip-Physical integrity against SHA256SUMS, index.json,
# per-task blobs.json, canonical file/dir modes (zero symlinks), and every
# task's self-addressed harbor-portable.json and frontierchip-physical.json seals.
#
# Usage:
#   physical/scripts/verify.sh [--tolerant] [--all | <task-id> ...]
#
# When explicit task IDs are passed, every named task must be materialized
# (via physical/scripts/materialize.sh) and every file is strictly verified.
# Without task IDs (or with --all), all committed files and index.json are
# verified; unmaterialized blobs are noted rather than failed, while partially
# materialized tasks fail closed.
set -euo pipefail
export LC_ALL=C

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PHYSICAL_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PHYSICAL_DIR"

tolerant=false
select_all=false
tasks=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tolerant) tolerant=true; shift ;;
    --all) select_all=true; shift ;;
    -h|--help)
      sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    -*) echo "error: unknown option: $1" >&2; exit 2 ;;
    *) tasks+=("$1"); shift ;;
  esac
done

if "$select_all" && [ "${#tasks[@]}" -gt 0 ]; then
  echo "error: pass either --all or explicit task IDs, not both" >&2
  exit 2
fi

[ -f SHA256SUMS ] || { echo "error: physical/SHA256SUMS not found" >&2; exit 1; }
[ -f index.json ] || { echo "error: physical/index.json not found" >&2; exit 1; }

python3 -B - "$tolerant" "${tasks[@]}" <<'PY'
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

tolerant = sys.argv[1] == "true"
selected = sys.argv[2:]
root = Path(".").resolve()

UNSEALED_DIGEST = "sha256:" + "0" * 64
JUNK_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
JUNK_DIRS = {".AppleDouble", "@eaDir", "__pycache__"}
TASK_EXTRA_METADATA = {"blobs.json", "harbor-portable.json", "presentation.json", "README.md"}


def is_junk(path: Path) -> bool:
    name = path.name
    if name in JUNK_NAMES or name.startswith("._") or name.startswith(".nfs"):
        return True
    return any(part in JUNK_DIRS for part in path.parts)


def canonical_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 << 20):
            h.update(chunk)
    return h.hexdigest()


def check_mode(path: Path, is_dir: bool) -> str | None:
    st = path.lstat()
    if stat.S_ISLNK(st.st_mode):
        return f"symlink not allowed: {path}"
    mode = stat.S_IMODE(st.st_mode)
    if is_dir:
        allowed = (0o755, 0o775, 0o757, 0o777) if tolerant else (0o755,)
    else:
        allowed = (
            (0o644, 0o664, 0o646, 0o666, 0o755, 0o775, 0o757, 0o777)
            if tolerant
            else (0o644, 0o755)
        )
    if mode not in allowed:
        return f"noncanonical mode {oct(mode)}: {path}"
    return None


errors: list[str] = []

# 1. Load SHA256SUMS
sums: dict[str, str] = {}
for lineno, line in enumerate((root / "SHA256SUMS").read_text(encoding="utf-8").splitlines(), start=1):
    if not line:
        continue
    if len(line) < 67 or line[64:66] != "  ":
        sys.stderr.write(f"FAIL: malformed SHA256SUMS line {lineno}\n")
        sys.exit(1)
    dig, rel = line[:64], line[66:]
    if rel in sums:
        sys.stderr.write(f"FAIL: duplicate SHA256SUMS entry: {rel}\n")
        sys.exit(1)
    sums[rel] = dig

# 2. Verify index.json consistency
index_doc = json.loads((root / "index.json").read_text(encoding="utf-8"))
blocks = index_doc.get("blocks", [])
index_tasks = index_doc.get("tasks", [])
if len(blocks) != 30:
    errors.append(f"index.json expected 30 blocks, got {len(blocks)}")
if len(index_tasks) != 120:
    errors.append(f"index.json expected 120 tasks, got {len(index_tasks)}")

all_tasks_on_disk = sorted(
    p.name for p in (root / "tasks").iterdir() if p.is_dir() and not p.is_symlink()
)
index_task_ids = sorted(t["task_id"] for t in index_tasks)
if all_tasks_on_disk != index_task_ids:
    errors.append("tasks/ directory list differs from index.json")

index_by_tid = {t["task_id"]: t for t in index_tasks}

if selected:
    unknown = sorted(set(selected) - set(all_tasks_on_disk))
    if unknown:
        sys.stderr.write(f"error: unknown task(s): {', '.join(unknown)}\n")
        sys.exit(1)
    target_tasks = selected
    require_materialized = True
else:
    target_tasks = all_tasks_on_disk
    require_materialized = False

checked_files = 0
unmaterialized_tasks = 0

# 3. Verify non-task files in physical/ (README.md, RELEASE, index.json, scripts/*)
if not selected:
    expected_top = {rel: dig for rel, dig in sums.items() if not rel.startswith("tasks/")}
    actual_top: set[str] = set()
    for item in sorted(root.iterdir()):
        if item.name in ("tasks", "SHA256SUMS", ".blob-cache", "blobs", "runtimes"):
            continue
        if is_junk(item):
            continue
        if item.is_dir():
            for dirpath, dirnames, filenames in os.walk(item):
                dp = Path(dirpath)
                dirnames[:] = [d for d in dirnames if not is_junk(dp / d)]
                if msg := check_mode(dp, is_dir=True):
                    errors.append(msg)
                for fname in filenames:
                    fp = dp / fname
                    if is_junk(fp):
                        continue
                    if msg := check_mode(fp, is_dir=False):
                        errors.append(msg)
                    rel = fp.relative_to(root).as_posix()
                    actual_top.add(rel)
                    exp = expected_top.get(rel)
                    if exp is None:
                        errors.append(f"unexpected file not in SHA256SUMS: {rel}")
                    elif sha256_file(fp) != exp:
                        errors.append(f"SHA-256 mismatch: {rel}")
                    else:
                        checked_files += 1
        else:
            if msg := check_mode(item, is_dir=False):
                errors.append(msg)
            rel = item.relative_to(root).as_posix()
            actual_top.add(rel)
            exp = expected_top.get(rel)
            if exp is None:
                errors.append(f"unexpected file not in SHA256SUMS: {rel}")
            elif sha256_file(item) != exp:
                errors.append(f"SHA-256 mismatch: {rel}")
            else:
                checked_files += 1
    for missing in sorted(set(expected_top) - actual_top):
        errors.append(f"missing file from SHA256SUMS: {missing}")

# 4. Verify each task
for task in target_tasks:
    task_dir = root / "tasks" / task
    prefix = f"tasks/{task}/"
    manifest_path = task_dir / "harbor-portable.json"
    if not manifest_path.is_file():
        errors.append(f"{prefix}harbor-portable.json: missing")
        continue
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    unsigned = {**manifest, "export_id": UNSEALED_DIGEST}
    expected_export_id = "sha256:" + hashlib.sha256(canonical_bytes(unsigned)).hexdigest()
    if manifest.get("export_id") != expected_export_id:
        errors.append(f"{prefix}harbor-portable.json: export_id self-address mismatch")
    elif raw_manifest != canonical_bytes(manifest) + b"\n":
        errors.append(f"{prefix}harbor-portable.json: non-canonical JSON encoding")

    # Verify frontierchip-physical.json self-addressed package_id & bounds presence
    cfg_path = task_dir / "tests" / "frontierchip-physical.json"
    if not cfg_path.is_file():
        errors.append(f"{prefix}tests/frontierchip-physical.json: missing")
    else:
        cfg = json.loads(cfg_path.read_bytes())
        cfg_body = {k: v for k, v in cfg.items() if k != "package_id"}
        exp_pkg = "sha256:" + hashlib.sha256(canonical_bytes(cfg_body)).hexdigest()
        if cfg.get("package_id") != exp_pkg:
            errors.append(f"{prefix}tests/frontierchip-physical.json: package_id mismatch")
        if cfg.get("package_id") != index_by_tid[task].get("package_id"):
            errors.append(f"{prefix}: package_id differs from index.json")
        cal = cfg.get("calibration")
        if not isinstance(cal, dict) or cal.get("kind") != "physical_bounds":
            errors.append(f"{prefix}: missing certified physical_bounds calibration")
        else:
            exp_cal_id = "sha256:" + hashlib.sha256(canonical_bytes(cal)).hexdigest()
            if cfg.get("calibration_id") != exp_cal_id:
                errors.append(f"{prefix}: calibration_id mismatch")

    blob_map: dict[str, dict[str, object]] = {}
    blobs_json_path = task_dir / "blobs.json"
    if blobs_json_path.is_file():
        blobs_doc = json.loads(blobs_json_path.read_text(encoding="utf-8"))
        for entry in blobs_doc.get("files", ()):
            blob_map[str(entry["path"])] = entry

    present_count = sum(1 for rel in blob_map if (task_dir / rel).exists())
    blobs_all = present_count == len(blob_map)
    blobs_none = present_count == 0
    if not blobs_all and not blobs_none:
        errors.append(
            f"{prefix}: partially materialized blobs ({present_count}/{len(blob_map)}); "
            f"run physical/scripts/materialize.sh {task}"
        )
    if require_materialized and blob_map and not blobs_all:
        errors.append(f"{prefix}: blobs not materialized; run physical/scripts/materialize.sh {task}")
    elif not require_materialized and blob_map and not blobs_all:
        unmaterialized_tasks += 1

    expected_task_sums = {rel: dig for rel, dig in sums.items() if rel.startswith(prefix)}
    expected_on_disk: dict[str, str] = {}
    for rel, dig in expected_task_sums.items():
        sub = rel[len(prefix):]
        if sub in blob_map and not blobs_all:
            continue
        expected_on_disk[rel] = dig

    actual_on_disk: dict[str, tuple[str, int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(task_dir):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames if not (tolerant and is_junk(dp / d))]
        if msg := check_mode(dp, is_dir=True):
            errors.append(msg)
        for fname in filenames:
            fpath = dp / fname
            if tolerant and is_junk(fpath):
                continue
            if msg := check_mode(fpath, is_dir=False):
                errors.append(msg)
                continue
            rel = fpath.relative_to(root).as_posix()
            st = fpath.lstat()
            actual_on_disk[rel] = (sha256_file(fpath), st.st_size, stat.S_IMODE(st.st_mode))

    for rel, exp_dig in sorted(expected_on_disk.items()):
        got = actual_on_disk.get(rel)
        if got is None:
            errors.append(f"missing expected file: {rel}")
        elif got[0] != exp_dig:
            errors.append(f"SHA-256 mismatch against SHA256SUMS: {rel}")
        else:
            checked_files += 1
    for extra in sorted(set(actual_on_disk) - set(expected_on_disk)):
        sub = extra[len(prefix):]
        if blobs_all and sub in blob_map:
            continue
        errors.append(f"unexpected file not in SHA256SUMS: {extra}")

    if blobs_all:
        for rel, entry in sorted(blob_map.items()):
            full_rel = prefix + rel
            got = actual_on_disk.get(full_rel)
            if got is None:
                errors.append(f"missing materialized blob: {full_rel}")
            elif got[0] != entry["sha256"] or got[1] != int(entry["size"]):
                errors.append(f"blob digest/size mismatch vs blobs.json: {full_rel}")
            else:
                checked_files += 1

    manifest_files = {str(item["path"]): item for item in manifest.get("files", ())}
    for sub, item in sorted(manifest_files.items()):
        if sub in blob_map and not blobs_all:
            continue
        full_rel = prefix + sub
        got = actual_on_disk.get(full_rel)
        if got is None:
            errors.append(f"missing harbor-portable.json file: {full_rel}")
        elif f"sha256:{got[0]}" != item["digest"] or got[1] != int(item["size"]):
            errors.append(f"harbor-portable.json seal mismatch: {full_rel}")
        elif not tolerant and got[2] != int(item["mode"]):
            errors.append(f"harbor-portable.json mode mismatch: {full_rel}")

if unmaterialized_tasks:
    sys.stderr.write(
        f"note: {unmaterialized_tasks} task(s) are not yet materialized; "
        f"run physical/scripts/materialize.sh <task-id> to fetch blobs\n"
    )

if errors:
    for line in errors[:40]:
        sys.stderr.write(f"FAIL: {line}\n")
    if len(errors) > 40:
        sys.stderr.write(f"FAIL: ... and {len(errors) - 40} more error(s)\n")
    sys.exit(1)

print(f"OK: {checked_files} files verified across {len(target_tasks)} task(s)")
PY
