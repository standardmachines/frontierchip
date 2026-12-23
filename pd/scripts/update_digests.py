#!/usr/bin/env python3
"""Refresh every committed digest from the files on disk, or check that none is stale.

Digests form a chain, so they are rebuilt in this order:

  build files -> file list in environment/Dockerfile -> docker-compose.yaml
  task payload -> harbor-portable.json (export_id) -> presentation.json, index.json
               -> dataset.toml -> pd/SHA256SUMS -> SHA256SUMS

pd/README.md is regenerated from README.md on the way, with absolute links.

`task_input_sha256` is not touched. It identifies the sealed kit held by the hosted
grader, so it can only change with a new grader release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_URL = "https://github.com/standardmachines/frontierchip/blob/main/"
UNSEALED = "sha256:" + "0" * 64
# Task files outside the harbor-portable.json seal.
UNSEALED_FILES = {"blobs.json", "harbor-portable.json", "presentation.json", "README.md"}
HARBOR_ROOT_FILES = {"task.toml", "instruction.md", "README.md"}
HARBOR_DIRS = {"environment", "tests", "solution"}
# Build files that hold the list's hash, or never reach the build.
UNLISTED_BUILD_FILES = {"Dockerfile", "Dockerfile.dockerignore", "docker-compose.yaml"}
FILE_LIST = re.compile(r'(?<=^COPY <<"LIST" /files\.sha256\n)(?:.*\n)*?(?=LIST\n)', re.MULTILINE)
CONTEXT_NAME = re.compile(r"\btask-files-[0-9a-f]{16}\b")
UNTRACKED_ROOTS = {".blob-cache", "blobs", "runtimes"}
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini", ".AppleDouble", "@eaDir", "__pycache__"}


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Tree:
    """Repository files with pending rewrites layered on top."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.pending: dict[str, bytes] = {}

    def read(self, rel: str) -> bytes:
        return self.pending[rel] if rel in self.pending else (self.root / rel).read_bytes()

    def write(self, rel: str, data: bytes) -> None:
        if self.read(rel) != data:
            self.pending[rel] = data

    def files(self, base: str) -> list[str]:
        top = self.root / base
        return sorted(
            path.relative_to(top).as_posix()
            for path in top.rglob("*")
            if path.is_file()
            and not JUNK & set(path.relative_to(top).parts)
            and not path.name.startswith(("._", ".nfs"))
        )


def list_build_files(tree: Tree, task: str, blob_paths: set[str]) -> None:
    """Write the list of files the image build checks, and its hash wherever the build needs it.

    The list starts with a hash of the rest of the Dockerfile. A change to either therefore changes
    the name of the build context, and Docker can't mix it up with another one. Blobs are left to
    fetch_blobs.py, which checks each one against blobs.json, a listed file.
    """
    base = f"pd/tasks/{task}/environment"
    dockerfile = tree.read(f"{base}/Dockerfile").decode()
    if len(FILE_LIST.findall(dockerfile)) != 1 or not CONTEXT_NAME.search(dockerfile):
        raise SystemExit(f"error: {base}/Dockerfile must list and check the task's files")
    rest = CONTEXT_NAME.sub("", FILE_LIST.sub("", dockerfile))
    listing = f"# {task}, rest of this Dockerfile {sha256(rest.encode())}\n" + "".join(
        f"{sha256(tree.read(f'{base}/{rel}'))}  {rel}\n"
        for rel in tree.files(base)
        if rel not in UNLISTED_BUILD_FILES and f"environment/{rel}" not in blob_paths
    )
    digest = sha256(listing.encode())
    name = f"task-files-{digest[:16]}"
    dockerfile = CONTEXT_NAME.sub(name, FILE_LIST.sub(lambda _: listing, dockerfile))
    tree.write(f"{base}/Dockerfile", dockerfile.encode())
    compose = json.loads(tree.read(f"{base}/docker-compose.yaml"))
    build = compose["services"]["main"]["build"]
    build["additional_contexts"] = {name: "."}
    build["args"]["FC_FILES_SHA256"] = digest
    tree.write(f"{base}/docker-compose.yaml", (json.dumps(compose, indent=2) + "\n").encode())


def seal_task(tree: Tree, task: str, row: dict[str, Any]) -> tuple[str, set[str]]:
    """Reseal one task. Return its Harbor package digest and its blob paths."""
    base = f"pd/tasks/{task}"
    blobs = json.loads(tree.read(f"{base}/blobs.json"))["files"]
    blob_paths = {entry["path"] for entry in blobs}
    list_build_files(tree, task, blob_paths)
    committed = [rel for rel in tree.files(base) if rel not in blob_paths]

    sealed = [
        {
            "digest": f"sha256:{entry['sha256']}",
            "executable": entry["mode"] == "0755",
            "mode": int(entry["mode"], 8),
            "path": entry["path"],
            "size": entry["size"],
        }
        for entry in blobs
    ]
    for rel in committed:
        if rel in UNSEALED_FILES:
            continue
        data = tree.read(f"{base}/{rel}")
        executable = bool((tree.root / base / rel).stat().st_mode & 0o111)
        sealed.append(
            {
                "digest": f"sha256:{sha256(data)}",
                "executable": executable,
                "mode": 0o755 if executable else 0o644,
                "path": rel,
                "size": len(data),
            }
        )

    manifest = json.loads(tree.read(f"{base}/harbor-portable.json"))
    manifest["files"] = sorted(sealed, key=lambda item: item["path"])
    manifest["export_id"] = UNSEALED
    export_id = manifest["export_id"] = f"sha256:{sha256(canonical(manifest))}"
    tree.write(f"{base}/harbor-portable.json", canonical(manifest) + b"\n")
    presentation = json.loads(tree.read(f"{base}/presentation.json"))
    presentation["export_id"] = export_id
    tree.write(f"{base}/presentation.json", canonical(presentation) + b"\n")
    row["export_id"] = export_id
    row["blob_count"] = len(blobs)
    row["logical_blob_bytes"] = sum(entry["size"] for entry in blobs)

    package = "".join(
        f"{rel}\0{sha256(tree.read(f'{base}/{rel}'))}\n"
        for rel in committed
        if rel in HARBOR_ROOT_FILES or rel.split("/")[0] in HARBOR_DIRS
    )
    return f"sha256:{sha256(package.encode())}", {f"tasks/{task}/{path}" for path in blob_paths}


def refresh(root: Path) -> dict[str, bytes]:
    """Return the new contents of every file holding a stale digest."""
    tree = Tree(root)
    index = json.loads(tree.read("pd/index.json"))
    dataset = tree.read("pd/dataset.toml").decode()
    blobs: set[str] = set()
    for row in index["tasks"]:
        task = row["task_id"]
        digest, task_blobs = seal_task(tree, task, row)
        blobs |= task_blobs
        entry = rf'(name = "standardmachines/{re.escape(task)}"\ndigest = ")[^"]*(")'
        dataset, count = re.subn(entry, rf"\g<1>{digest}\g<2>", dataset)
        if count != 1:
            raise SystemExit(f"error: pd/dataset.toml must list {task} exactly once")
    tree.write("pd/index.json", (json.dumps(index, indent=2) + "\n").encode())
    tree.write("pd/dataset.toml", dataset.encode())

    # The copy sits in another directory, where links relative to the root would break.
    readme = re.sub(
        r"\]\((?!https?:|mailto:|#)([^)]+)\)", rf"]({REPO_URL}\1)", tree.read("README.md").decode()
    )
    tree.write("pd/README.md", readme.encode())

    names = [
        rel
        for rel in tree.files("pd")
        if rel != "SHA256SUMS" and rel not in blobs and rel.split("/")[0] not in UNTRACKED_ROOTS
    ]
    sums = "".join(f"{sha256(tree.read(f'pd/{rel}'))}  {rel}\n" for rel in names)
    tree.write("pd/SHA256SUMS", sums.encode())
    shared = [line.split("  ", 1)[1] for line in tree.read("SHA256SUMS").decode().splitlines()]
    sums = "".join(f"{sha256(tree.read(rel))}  {rel}\n" for rel in shared)
    tree.write("SHA256SUMS", sums.encode())
    return tree.pending


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--check", action="store_true", help="report stale files and exit 1 if there are any"
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    stale = refresh(args.repo_root)
    if not stale:
        print("OK: every digest matches its files")
        return 0
    if args.check:
        for rel in sorted(stale):
            print(f"FAIL: stale digest in {rel}", file=sys.stderr)
        print("Run pd/scripts/update_digests.py and commit the result.", file=sys.stderr)
        return 1
    for rel, data in stale.items():
        (args.repo_root / rel).write_bytes(data)
    print(
        f"updated {len(stale)} file(s): {', '.join(sorted(stale)[:8])}"
        f"{' ...' if len(stale) > 8 else ''}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
