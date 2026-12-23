"""The digest chain must be current, and one refresh must repair any edit to a task."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import update_digests  # noqa: E402

REPO = SCRIPTS.parents[1]
TASK = "opencores-jpeg-encoder-edap"  # The quickstart task, so every release has it.


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository holding one real task."""
    names = [line.split("  ", 1)[1] for line in (REPO / "SHA256SUMS").read_text().splitlines()]
    for name in ["SHA256SUMS", "pd/README.md", "pd/index.json", "pd/dataset.toml", *names]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / name, tmp_path / name)
    shutil.copytree(REPO / "pd/tasks" / TASK, tmp_path / "pd/tasks" / TASK)
    index_path = tmp_path / "pd/index.json"
    index = json.loads(index_path.read_text())
    index["tasks"] = [row for row in index["tasks"] if row["task_id"] == TASK]
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    assert update_digests.main(["--repo-root", str(tmp_path)]) == 0
    return tmp_path


def test_repository_digests_are_current() -> None:
    assert sorted(update_digests.refresh(REPO)) == []


def test_refresh_repairs_every_link_after_an_edit(repo: Path) -> None:
    def run(*args: str) -> int:
        return update_digests.main([*args, "--repo-root", str(repo)])

    task = repo / "pd/tasks" / TASK
    assert run("--check") == 0
    before = json.loads((task / "harbor-portable.json").read_text())["export_id"]
    (task / "instruction.md").write_text("changed\n")
    stale = {
        f"pd/tasks/{TASK}/harbor-portable.json",
        f"pd/tasks/{TASK}/presentation.json",
        "pd/index.json",
        "pd/dataset.toml",
        "pd/SHA256SUMS",
        "SHA256SUMS",
    }
    assert set(update_digests.refresh(repo)) == stale
    assert run("--check") == 1
    assert run() == 0
    assert run("--check") == 0

    export_id = json.loads((task / "harbor-portable.json").read_text())["export_id"]
    assert export_id != before
    assert json.loads((task / "presentation.json").read_text())["export_id"] == export_id
    row = json.loads((repo / "pd/index.json").read_text())["tasks"][0]
    assert row["export_id"] == export_id
    for sums in (repo / "SHA256SUMS", repo / "pd/SHA256SUMS"):
        for line in sums.read_text().splitlines():
            digest, name = line.split("  ", 1)
            assert hashlib.sha256((sums.parent / name).read_bytes()).hexdigest() == digest, name


def test_materialized_blobs_do_not_change_digests(repo: Path) -> None:
    task = repo / "pd/tasks" / TASK
    entry = json.loads((task / "blobs.json").read_text())["files"][0]
    blob = task / entry["path"]
    blob.parent.mkdir(parents=True, exist_ok=True)
    blob.write_bytes(b"materialized")
    assert update_digests.refresh(repo) == {}


def test_hub_readme_follows_the_main_readme(repo: Path) -> None:
    (repo / "README.md").write_text("[a](LICENSE) [b](https://example.com) [c](#top)\n")
    assert update_digests.main(["--repo-root", str(repo)]) == 0
    assert (repo / "pd/README.md").read_text() == (
        f"[a]({update_digests.REPO_URL}LICENSE) [b](https://example.com) [c](#top)\n"
    )


def build_check(task: Path, scratch: Path) -> subprocess.CompletedProcess[str]:
    """Run the Dockerfile step that checks the task's files, against a task folder."""
    dockerfile = (task / "environment/Dockerfile").read_text()
    step = re.search(r"^RUN --mount=\S+ --mount=\S+ \\\n((?:.*\\\n)*.*)\n", dockerfile, re.MULTILINE)
    listing = update_digests.FILE_LIST.search(dockerfile)
    compose = json.loads((task / "environment/docker-compose.yaml").read_text())
    build = compose["services"]["main"]["build"]
    assert step and listing
    assert build["additional_contexts"] == {
        name: "." for name in update_digests.CONTEXT_NAME.findall(dockerfile)
    }
    scratch.mkdir()
    (scratch / "files.sha256").write_text(listing[0])
    script = step[1].replace("/task-file-list/", f"{scratch}/").replace("/tmp/wrong", f"{scratch}/wrong")
    return subprocess.run(
        ["sh", "-c", script.replace("/task-files;", f"{task}/environment;")],
        env={**os.environ, **build["args"]},
        capture_output=True,
        text=True,
    )


@pytest.mark.skipif(sys.platform != "linux", reason="needs the sha256sum of the Linux image")
@pytest.mark.parametrize("name", ["workspace/objective.json", "submit", "blobs.json"])
def test_build_stops_on_a_file_of_the_same_size_and_time(
    repo: Path, tmp_path: Path, name: str
) -> None:
    task = repo / "pd/tasks" / TASK
    clean = build_check(task, tmp_path / "clean")
    assert (clean.returncode, clean.stdout) == (0, "")

    path = task / "environment" / name
    before = path.stat()
    data = path.read_bytes()
    path.write_bytes(data[:-2] + bytes([data[-2] ^ 1]) + data[-1:])
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size
    foreign = build_check(task, tmp_path / "foreign")
    assert foreign.returncode == 1
    assert f"{name}: FAILED" in foreign.stdout
    assert "docker builder prune --force --filter type=source.local" in foreign.stdout

    # A deliberate edit passes after a refresh, under a new context name.
    old = (task / "environment/docker-compose.yaml").read_text()
    assert update_digests.main(["--repo-root", str(repo)]) == 0
    assert (task / "environment/docker-compose.yaml").read_text() != old
    assert build_check(task, tmp_path / "edited").returncode == 0


def test_every_build_lists_the_files_it_copies() -> None:
    for environment in sorted((REPO / "pd/tasks").glob("*/environment")):
        dockerfile = (environment / "Dockerfile").read_text()
        assert not re.search(r"^COPY (?!--from=task-files-|<<|\. /$)", dockerfile, re.MULTILINE)
        listing = update_digests.FILE_LIST.search(dockerfile)
        assert listing, environment
        listed = {line.split("  ", 1)[1] for line in listing[0].splitlines()[1:]}
        assert {"submit", "episode.py", "blobs.json", "workspace/objective.json"} <= listed
