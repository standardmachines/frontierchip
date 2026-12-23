"""Bind pd/dataset.toml, the Harbor dataset manifest, to the checked-out task tree.

`harbor sync` and `harbor publish` only refresh digests for tasks that are direct
children of the manifest's directory. Ours live in pd/tasks/, so a stale digest would
silently publish a dataset that points at a previous release.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path

import pytest

PD = Path(__file__).resolve().parents[2]
MANIFEST = tomllib.loads((PD / "dataset.toml").read_text(encoding="utf-8"))
INDEX = json.loads((PD / "index.json").read_text(encoding="utf-8"))
RELEASE = (PD / "RELEASE").read_text(encoding="utf-8").strip()


def harbor_digest(task: Path) -> str:
    """Harbor's package digest of the committed files, ignoring materialized blobs."""
    blobs = {item["path"] for item in json.loads((task / "blobs.json").read_bytes())["files"]}
    paths = [task / name for name in ("task.toml", "instruction.md", "README.md")]
    for name in ("environment", "tests", "solution"):
        paths += (task / name).rglob("*")
    files = {
        path.relative_to(task).as_posix(): path
        for path in paths
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"
    }
    outer = hashlib.sha256()
    for rel in sorted(files.keys() - blobs):
        outer.update(f"{rel}\0{hashlib.sha256(files[rel].read_bytes()).hexdigest()}\n".encode())
    return f"sha256:{outer.hexdigest()}"


def test_manifest_lists_every_task_once() -> None:
    names = [task["name"].removeprefix("standardmachines/") for task in MANIFEST["tasks"]]
    assert sorted(names) == sorted(task["task_id"] for task in INDEX["tasks"])


@pytest.mark.parametrize("task", MANIFEST["tasks"], ids=lambda task: task["name"].split("/")[1])
def test_task_digest_matches_tree(task: dict[str, str]) -> None:
    assert task["digest"] == harbor_digest(PD / "tasks" / task["name"].split("/")[1])


def test_release_metadata_is_current() -> None:
    metadata = MANIFEST["metadata"]
    assert MANIFEST["dataset"]["version"] == INDEX["benchmark_release"] == RELEASE
    assert metadata["publish_command"].split("--tag ")[1].split()[0] == RELEASE
    assert metadata["blob_base_url"] == INDEX["blob_store"]["default_base_url"]
    assert metadata["task_count"] == len(MANIFEST["tasks"])
