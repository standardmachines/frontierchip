#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PD_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

tolerant=false
select_all=false
preflight=false
tasks=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tolerant) tolerant=true; shift ;;
    --preflight) preflight=true; shift ;;
    --all) select_all=true; shift ;;
    -h|--help)
      cat <<'EOF'
Usage:
  pd/scripts/verify.sh [--tolerant] [--all | <task-id> ...]
  pd/scripts/verify.sh --preflight <task-id> ...
EOF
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
if "$preflight" && { "$tolerant" || [ "${#tasks[@]}" -eq 0 ]; }; then
  echo "error: --preflight requires explicit task IDs and strict checkout modes" >&2
  exit 2
fi

cd "$PD_DIR"
[ -f SHA256SUMS ] || { echo "error: pd/SHA256SUMS not found" >&2; exit 1; }
[ -f index.json ] || { echo "error: pd/index.json not found" >&2; exit 1; }

python3 -B - "$tolerant" "$preflight" ${tasks[@]+"${tasks[@]}"} <<'PY'
import hashlib
import json
import os
import re
import stat
import sys
import tomllib
from collections import Counter
from pathlib import Path

tolerant = sys.argv[1] == "true"
preflight = sys.argv[2] == "true"
selected = sys.argv[3:]
root = Path(".").resolve()

UNSEALED_DIGEST = "sha256:" + "0" * 64
JUNK_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
JUNK_DIRS = {".AppleDouble", "@eaDir", "__pycache__"}
TASK_EXTRA_METADATA = {"blobs.json", "harbor-portable.json", "presentation.json", "README.md"}
OBJECTIVES = ("area", "edap", "fmax", "power")
EDAP_ONLY_OBJECTIVES = ("edap",)
RELEASE_OBJECTIVES = {
    "1.0": OBJECTIVES,
    "1.1": OBJECTIVES,
    "1.2": OBJECTIVES,
    "1.5": EDAP_ONLY_OBJECTIVES,
}


def active_objectives(release: str) -> tuple[str, ...]:
    """Return the required objectives for a FrontierChip release version."""
    match = re.fullmatch(r"([0-9]+\.[0-9]+)\.[0-9]+(?:-regraded)?", release)
    if not match or match.group(1) not in RELEASE_OBJECTIVES:
        raise ValueError(f"unsupported or invalid release version: {release!r}")
    return RELEASE_OBJECTIVES[match.group(1)]
REQUIRED_METADATA = (
    "blobs.json",
    "presentation.json",
    "task.toml",
    "environment/Dockerfile",
    "environment/workspace/objective.json",
    "tests/test.sh",
)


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


def parent_dirs(paths) -> set[str]:
    return {parent.as_posix() for path in paths for parent in Path(path).parents if parent != Path(".")}


def read_root_file(name: str) -> bytes:
    path = root / name
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            sys.exit(f"FAIL: expected regular file: {name}")
        return path.read_bytes()
    except OSError as exc:
        sys.exit(f"FAIL: cannot read {name} ({exc})")


def normalize_mode(raw_mode: int) -> int:
    """Normalize filesystem permission bits for checkout verification.

    Default and --preflight accept group-write (0o020, e.g. 0664/0775 from
    umask 002) while rejecting world-write (0o002) and noncanonical execute
    or special bits. --tolerant also ignores world-write (0o022).
    """
    return raw_mode & ~(0o022 if tolerant else 0o020)


def check_operators() -> None:
    """Bind the PD inventory and shared root files to the same checkout."""
    shared = (
        "LICENSE",
        "README.md",
        "THIRD_PARTY_NOTICES.md",
        "cli/pyproject.toml",
        "cli/src/frontierchip/__init__.py",
        "cli/src/frontierchip/api.py",
        "cli/src/frontierchip/artifacts.py",
        "cli/src/frontierchip/cli.py",
        "cli/src/frontierchip/contract.py",
        "cli/src/frontierchip/crypto.py",
        "cli/src/frontierchip/doctor.py",
        "cli/src/frontierchip/summarize.py",
        "pd/SHA256SUMS",
    )
    try:
        checksums = []
        for name in shared:
            path = root.parent / name
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode):
                raise ValueError(f"expected a regular file: {name}")
            mode = normalize_mode(stat.S_IMODE(st.st_mode))
            if mode != 0o644:
                errors.append(f"noncanonical mode {oct(stat.S_IMODE(st.st_mode))} for {name}")
            checksums.append(f"{sha256_file(path)}  {name}\n")
        if read_root_file("../SHA256SUMS") != "".join(checksums).encode():
            errors.append("shared files differ from repository SHA256SUMS")
    except (OSError, ValueError) as exc:
        errors.append(f"cannot verify shared operator files: {exc}")


def inventory(base: Path, *, ignore_junk: bool) -> tuple[dict[str, os.stat_result], set[str]]:
    """Inspect every entry with lstat before descending or opening any file."""
    files: dict[str, os.stat_result] = {}
    directories: set[str] = set()
    pending = [base]
    while pending:
        path = pending.pop()
        rel = path.relative_to(root).as_posix()
        st = path.lstat()
        is_dir = stat.S_ISDIR(st.st_mode)
        if stat.S_ISLNK(st.st_mode):
            errors.append(f"symlink not allowed: {rel}")
            continue
        if not is_dir and not stat.S_ISREG(st.st_mode):
            errors.append(f"expected regular file or directory: {rel}")
            continue
        if ignore_junk and is_junk(path.relative_to(root)):
            continue
        mode = normalize_mode(stat.S_IMODE(st.st_mode))
        if mode != 0o755 and (is_dir or mode != 0o644):
            errors.append(f"noncanonical mode {oct(stat.S_IMODE(st.st_mode))}: {rel}")
        if is_dir:
            directories.add(rel)
            pending.extend(path.iterdir())
        else:
            files[rel] = st
    return files, directories


def check_fields(source: str, actual: dict, **expected) -> None:
    if not isinstance(actual, dict):
        raise ValueError(f"{source}: expected a metadata object")
    for key, value in expected.items():
        if key not in actual or actual[key] != value or type(actual[key]) is not type(value):
            errors.append(f"{source}: {key} mismatch (expected {value!r})")


def valid_path(name: str) -> bool:
    path = Path(name)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts and path.as_posix() == name


def files_by_path(source: str, entries: list) -> dict:
    result = {}
    for item in entries:
        name = item["path"]
        if not valid_path(name):
            raise ValueError(f"{source}: invalid path {name!r}")
        if name in result:
            raise ValueError(f"{source}: duplicate path {name}")
        result[name] = item
    return result


def check_catalog() -> None:
    if any(not valid_path(b) or "/" in b for b in block_by_id):
        raise ValueError("invalid index.json block identifier")
    if not blocks or len(block_by_id) != len(blocks):
        raise ValueError("index.json requires unique blocks")
    if sorted(t["task_id"] for t in index_tasks) != all_tasks_on_disk:
        raise ValueError("index.json and tasks/ must hold the same unique tasks")
    for rel in sums:
        if rel.startswith("tasks/") and rel.split("/")[1] not in index_by_tid:
            raise ValueError(f"unknown task in SHA256SUMS: {rel}")
    release = read_root_file("RELEASE").decode("utf-8").strip()
    objectives = active_objectives(release)
    expected = {f"{block}-{goal}" for block in block_by_id for goal in objectives}
    if set(index_by_tid) != expected:
        raise ValueError(
            f"index.json must contain all {len(objectives)} objective(s) "
            f"({', '.join(objectives)}) per block for release {release}"
        )
    check_fields(
        "index.json",
        index_doc,
        release=release,
        suite="frontierchip-pd",
        schema_version=2,
        profile="hosted-public",
    )
    check_fields(
        "index.json summary",
        index_doc["summary"],
        blocks=len(blocks),
        tasks=len(index_tasks),
        objectives=len(objectives),
        pdks=dict(Counter(b["pdk"] for b in blocks)),
        tiers=dict(Counter(b["tier"] for b in blocks)),
    )
    if not isinstance(index_doc["blob_store"], dict):
        raise ValueError("index.json: invalid blob_store")
    images = index_doc["images"]
    check_fields("index.json images", images, platform="linux/amd64")
    if not re.fullmatch("[0-9a-f]{40}", index_doc["environment_commit"]):
        raise ValueError("invalid environment_commit")
    if set(images) != {"agent", "platform"}:
        raise ValueError("hosted-public index.json images must contain only agent and platform")
    if not re.fullmatch(r".+@sha256:[0-9a-f]{64}", images["agent"]):
        raise ValueError("invalid agent image digest")
    allowed_block_keys = {
        "description", "domain", "domain_group", "id", "instances", "io_pads",
        "license", "license_file", "license_full", "license_root", "macros",
        "name", "pdk", "primary_clock", "resources", "standard_cells", "tier",
        "top", "upstream_label", "upstream_license_path", "upstream_repo",
        "upstream_revision", "upstream_url",
    }
    allowed_task_keys = {
        "blob_count", "block_id", "default_period_fs", "export_id",
        "logical_blob_bytes", "max_artifact_bytes", "objective", "pdk",
        "route_recipe", "target_period_fs", "task_id", "task_input_sha256", "tier",
    }
    for task, row in index_by_tid.items():
        block_id, goal = task.rsplit("-", 1)
        block = block_by_id[block_id]
        if not set(block).issubset(allowed_block_keys) or not set(row).issubset(allowed_task_keys):
            raise ValueError(f"{task}: hosted-public catalog contains unexpected keys")
        check_fields(
            f"index.json {task}",
            row,
            block_id=block_id,
            objective=goal,
            pdk=block["pdk"],
            tier=block["tier"],
        )


def check_license(block: dict, files: dict) -> None:
    location = block.get("license_root", "workspace")
    path = block["license_file"]
    if not valid_path(path):
        raise ValueError(f"invalid license_file {path!r}")
    if location == "workspace":
        if "environment/workspace/" + path not in files:
            raise ValueError(f"license_file absent from task seal: {path}")
    elif location == "pd":
        if not path.startswith("licenses/") or path not in sums:
            raise ValueError(f"license_file absent from pd/licenses or SHA256SUMS: {path}")
        license_path = root / path
        try:
            st = license_path.lstat()
        except OSError:
            st = None
        if st is None or not stat.S_ISREG(st.st_mode) or sha256_file(license_path) != sums[path]:
            raise ValueError(f"missing or mismatched pd license_file: {path}")
    else:
        raise ValueError(f"unknown license_root {location!r}")


def check_task(task: str, task_dir: Path, manifest: dict, files: dict) -> None:
    row = index_by_tid[task]
    block = block_by_id[row["block_id"]]
    check_license(block, files)
    tests_entries = sorted(p.name for p in (task_dir / "tests").iterdir())
    if tests_entries != ["test.sh"]:
        raise ValueError(f"{task}: tests/ must contain only test.sh (found {tests_entries})")
    commit = index_doc["environment_commit"]
    check_fields(f"index.json {task}", row, export_id=manifest["export_id"])
    check_fields(
        f"{task} harbor-portable.json",
        manifest,
        family=task,
        grading_mode="hosted_api",
        environment_commit=commit,
    )
    presentation = json.loads((task_dir / "presentation.json").read_bytes())
    check_fields(f"{task} presentation.json", presentation, export_id=manifest["export_id"])
    spec = tomllib.loads((task_dir / "task.toml").read_text())
    check_fields(
        f"{task} task.toml",
        spec["task"],
        name=f"standardmachines/{task}",
        version=index_doc["release"],
    )
    check_fields(
        f"{task} task.toml",
        spec["metadata"],
        task_id=task,
        route_recipe=row["route_recipe"],
        grading_mode="hosted_api",
    )
    agent_image = index_doc["images"]["agent"]
    dockerfile = (task_dir / "environment/Dockerfile").read_text().splitlines()
    # The last stage is the image. The earlier ones only hold the task's files and their list.
    if [line for line in dockerfile if line.startswith("FROM ")][-1:] != [f"FROM {agent_image}"]:
        raise ValueError("environment/Dockerfile: agent image differs from index.json")
    resources = block["resources"]
    limits = {k: resources[k] for k in ("cpus", "memory_mb", "storage_mb")}
    check_fields(f"{task} task.toml agent", spec["environment"], **limits)
    workspace = json.loads((task_dir / "environment/workspace/objective.json").read_bytes())
    primary = block["primary_clock"]
    check_fields(
        f"{task} objective.json",
        workspace,
        design_id=block["id"],
        platform=block["pdk"],
        primary_clock=primary,
        top=block["top"],
        objective=row["objective"],
    )
    if row["objective"] in ("area", "power"):
        if workspace.get("operating_point") != {"target_period_fs": row["target_period_fs"]}:
            raise ValueError("objective.json: target_period_fs mismatch vs index.json")
    else:
        if workspace.get("operating_point") != {"nominal_period_fs": row["default_period_fs"]}:
            raise ValueError("objective.json: nominal_period_fs mismatch vs index.json")
    if not any(
        row["route_recipe"] in workspace["inputs"].get(field, ())
        for field in ("routing_recipes", "example_routes")
    ):
        raise ValueError("route_recipe absent from workspace inputs")
    for paths in workspace["inputs"].values():
        for name in paths:
            if f"environment/workspace/{name}" not in files:
                raise ValueError(f"workspace input absent from task seal: {name}")


def check_blobs(task: str, task_dir: Path, files: dict, committed: set[str]) -> dict:
    doc = json.loads((task_dir / "blobs.json").read_bytes())
    check_fields(f"{task} blobs.json", doc, schema_version=1)
    blobs = files_by_path("blobs.json", doc["files"])
    if set(files) != (committed - TASK_EXTRA_METADATA) | blobs.keys() or committed & blobs.keys():
        raise ValueError("task seal must cover exactly the committed payload and disjoint blob paths")
    for name, entry in blobs.items():
        digest, size, mode = entry["sha256"], entry["size"], entry["mode"]
        if not re.fullmatch("[0-9a-f]{64}", digest) or type(size) is not int or size < 0:
            raise ValueError(f"blobs.json: invalid digest or size for {name}")
        if mode not in ("0644", "0755"):
            raise ValueError(f"blobs.json: invalid mode for {name}")
        check_fields(
            f"{task} blobs.json vs seal {name}",
            files[name],
            digest=f"sha256:{digest}",
            size=size,
            mode=int(mode, 8),
            executable=mode == "0755",
        )
        if object_sizes.setdefault(digest, size) != size:
            raise ValueError(f"blobs.json: inconsistent size for {digest}")
    check_fields(
        f"index.json {task}",
        index_by_tid[task],
        blob_count=len(blobs),
        logical_blob_bytes=sum(item["size"] for item in blobs.values()),
    )
    return blobs


errors: list[str] = []
object_sizes: dict[str, int] = {}

sums: dict[str, str] = {}
for lineno, line in enumerate(read_root_file("SHA256SUMS").decode("utf-8").splitlines(), start=1):
    if not line:
        continue
    if len(line) < 67 or line[64:66] != "  ":
        sys.stderr.write(f"FAIL: malformed SHA256SUMS line {lineno}\n")
        sys.exit(1)
    dig, rel = line[:64], line[66:]
    if not valid_path(rel) or not re.fullmatch("[0-9a-f]{64}", dig):
        sys.exit(f"FAIL: invalid SHA256SUMS line {lineno}")
    if rel in sums:
        sys.stderr.write(f"FAIL: duplicate SHA256SUMS entry: {rel}\n")
        sys.exit(1)
    sums[rel] = dig

tasks_dir = root / "tasks"
if tasks_dir.is_symlink() or not tasks_dir.is_dir():
    sys.exit("FAIL: missing or invalid tasks/ directory")

try:
    index_doc = json.loads(read_root_file("index.json"))
    blocks = index_doc["blocks"]
    index_tasks = index_doc["tasks"]
    all_tasks_on_disk: list[str] = []
    for path in sorted(tasks_dir.iterdir()):
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            errors.append(f"symlink not allowed: tasks/{path.name}")
            continue
        if tolerant and is_junk(Path(path.name)) and (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
            continue
        if not stat.S_ISDIR(st.st_mode):
            errors.append(f"unexpected entry: tasks/{path.name}")
            continue
        all_tasks_on_disk.append(path.name)
    block_by_id = {b["id"]: b for b in blocks}
    index_by_tid = {t["task_id"]: t for t in index_tasks}
    check_catalog()
except (KeyError, TypeError, ValueError, OSError) as exc:
    sys.exit(f"FAIL: invalid index.json: {exc}")

if selected:
    if len(set(selected)) != len(selected):
        sys.exit("error: duplicate task ID")
    unknown = sorted(set(selected) - set(all_tasks_on_disk))
    if unknown:
        sys.stderr.write(f"error: unknown task(s): {', '.join(unknown)}\n")
        sys.exit(1)
    target_tasks = selected
    require_materialized = not preflight
else:
    target_tasks = all_tasks_on_disk
    require_materialized = False

unmaterialized_tasks = 0


def check_shared() -> int:
    check_operators()
    checked = 0
    expected_top = {rel: dig for rel, dig in sums.items() if not rel.startswith("tasks/")}
    actual_top: dict[str, os.stat_result] = {}
    actual_top_dirs: set[str] = set()
    for item in sorted(root.iterdir()):
        if item.name in ("tasks", "SHA256SUMS", ".blob-cache", "blobs", "runtimes"):
            continue
        item_files, item_dirs = inventory(item, ignore_junk=True)
        actual_top.update(item_files)
        actual_top_dirs.update(item_dirs)
    for rel in sorted(actual_top_dirs - parent_dirs(expected_top)):
        errors.append(f"unexpected directory: {rel}")
    for rel in sorted(actual_top):
        exp = expected_top.get(rel)
        if exp is None:
            errors.append(f"unexpected file not in SHA256SUMS: {rel}")
        elif sha256_file(root / rel) != exp:
            errors.append(f"SHA-256 mismatch: {rel}")
        else:
            checked += 1
    for name in ("scripts/materialize.sh", "scripts/verify.sh"):
        if name not in actual_top or stat.S_IMODE(actual_top[name].st_mode) & 0o111 != 0o111:
            errors.append(f"missing or non-executable entry point: {name}")
    for missing in sorted(set(expected_top) - actual_top.keys()):
        errors.append(f"missing file from SHA256SUMS: {missing}")
    return checked


checked_files = check_shared()

for task in target_tasks:
    task_dir = root / "tasks" / task
    prefix = f"tasks/{task}/"
    expected_task_sums = {rel: dig for rel, dig in sums.items() if rel.startswith(prefix)}
    committed = {rel[len(prefix):] for rel in expected_task_sums}
    files, directories = inventory(task_dir, ignore_junk=tolerant)
    if prefix + "harbor-portable.json" not in files:
        errors.append(f"{prefix}harbor-portable.json: missing or invalid")
        continue
    try:
        raw_manifest = (task_dir / "harbor-portable.json").read_bytes()
        manifest = json.loads(raw_manifest)
        unsigned = {**manifest, "export_id": UNSEALED_DIGEST}
        expected_export_id = "sha256:" + hashlib.sha256(canonical_bytes(unsigned)).hexdigest()
        if manifest.get("export_id") != expected_export_id:
            raise ValueError("harbor-portable.json: export_id self-address mismatch")
        if raw_manifest != canonical_bytes(manifest) + b"\n":
            raise ValueError("harbor-portable.json: non-canonical JSON encoding")
        manifest_files = files_by_path("harbor-portable.json", manifest["files"])
        allowed_dirs = parent_dirs(expected_task_sums)
        if "directories" in manifest:
            declared = files_by_path("harbor-portable.json directories", manifest["directories"])
            allowed_dirs.update(prefix + rel for rel in declared)
        for rel in sorted(directories - allowed_dirs):
            errors.append(f"unexpected directory: {rel}")
        for name in REQUIRED_METADATA:
            if prefix + name not in files:
                raise ValueError(f"missing or invalid {name}")
        check_task(task, task_dir, manifest, manifest_files)
        blob_map = check_blobs(task, task_dir, manifest_files, committed)
    except (KeyError, IndexError, TypeError, ValueError, OSError, AttributeError, OverflowError) as exc:
        errors.append(f"{prefix}: invalid task metadata: {exc}")
        continue

    present_count = sum(1 for rel in blob_map if prefix + rel in files)
    blobs_all = not preflight and present_count == len(blob_map)
    blobs_none = present_count == 0
    if not preflight and not blobs_all and not blobs_none:
        errors.append(
            f"{prefix}: partially materialized blobs ({present_count}/{len(blob_map)}); "
            f"run pd/scripts/materialize.sh {task}"
        )
    if require_materialized and blob_map and not blobs_all:
        errors.append(f"{prefix}: blobs not materialized; run pd/scripts/materialize.sh {task}")
    elif not preflight and not require_materialized and blob_map and not blobs_all:
        unmaterialized_tasks += 1

    actual_on_disk: dict[str, tuple[str, int, int]] = {}
    for rel, st in files.items():
        if preflight and rel[len(prefix):] in blob_map:
            continue
        actual_on_disk[rel] = (sha256_file(root / rel), st.st_size, stat.S_IMODE(st.st_mode))

    for rel, exp_dig in sorted(expected_task_sums.items()):
        got = actual_on_disk.get(rel)
        if got is None:
            errors.append(f"missing expected file: {rel}")
        elif got[0] != exp_dig:
            errors.append(f"SHA-256 mismatch against SHA256SUMS: {rel}")
        else:
            checked_files += 1
    for extra in sorted(set(actual_on_disk) - set(expected_task_sums)):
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

    for sub, item in sorted(manifest_files.items()):
        if sub in blob_map and not blobs_all:
            continue
        full_rel = prefix + sub
        got = actual_on_disk.get(full_rel)
        if got is None:
            errors.append(f"missing harbor-portable.json file: {full_rel}")
        elif f"sha256:{got[0]}" != item["digest"] or got[1] != int(item["size"]):
            errors.append(f"harbor-portable.json seal mismatch: {full_rel}")
        elif normalize_mode(got[2]) != int(item["mode"]):
            errors.append(f"harbor-portable.json mode mismatch: {full_rel}")

if not selected and not errors:
    logical = sum(task["logical_blob_bytes"] for task in index_tasks)
    stored = sum(object_sizes.values())
    check_fields(
        "index.json blob_store",
        index_doc.get("blob_store", {}),
        logical_bytes=logical,
        stored_bytes=stored,
        unique_blobs=len(object_sizes),
        dedup_ratio=round(logical / stored, 2) if stored else 0.0,
    )

if unmaterialized_tasks:
    sys.stderr.write(
        f"note: {unmaterialized_tasks} task(s) are not yet materialized; "
        f"run pd/scripts/materialize.sh <task-id> to fetch blobs\n"
    )

if errors:
    for line in errors[:40]:
        sys.stderr.write(f"FAIL: {line}\n")
    if len(errors) > 40:
        sys.stderr.write(f"FAIL: ... and {len(errors) - 40} more error(s)\n")
    sys.exit(1)

if preflight:
    print(f"Preflight: {len(target_tasks)} task(s) checked, downloaded payloads excluded")
else:
    print(f"OK: {checked_files} PD files and shared operator files verified across {len(target_tasks)} task(s)")
PY
