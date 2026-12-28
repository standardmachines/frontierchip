"""Automated pytest coverage for pd/scripts/verify.sh umask 002 and permission guards."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_VERIFY_SH = _REPO_ROOT / "pd" / "scripts" / "verify.sh"
_MATERIALIZE_SH = _REPO_ROOT / "pd" / "scripts" / "materialize.sh"
_OBJECTIVES = ("area", "edap", "fmax", "power")
_UNSEALED_DIGEST = "sha256:" + "0" * 64
_AGENT_IMAGE = "ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:" + "1" * 64
_SHARED_FILES = (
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_json(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _build_synthetic_repo(
    root: Path,
    *,
    release: str = "1.1.0",
    objectives: tuple[str, ...] = _OBJECTIVES,
) -> Path:
    """Create a minimal valid 30-block FrontierChip repo for verify.sh tests."""
    pd_dir = root / "pd"
    (pd_dir / "scripts").mkdir(parents=True)
    (pd_dir / "licenses").mkdir(parents=True)
    (pd_dir / "tasks").mkdir(parents=True)

    # Copy actual verify.sh and materialize.sh under test.
    shutil.copy2(_VERIFY_SH, pd_dir / "scripts" / "verify.sh")
    shutil.copy2(_MATERIALIZE_SH, pd_dir / "scripts" / "materialize.sh")
    os.chmod(pd_dir / "scripts" / "verify.sh", 0o755)
    os.chmod(pd_dir / "scripts" / "materialize.sh", 0o755)

    (pd_dir / "RELEASE").write_text(f"{release}\n", encoding="utf-8")
    (pd_dir / "licenses" / "lic.txt").write_text("Apache-2.0\n", encoding="utf-8")

    blocks: list[dict[str, object]] = []
    index_tasks: list[dict[str, object]] = []
    env_commit = "a" * 40

    for idx in range(30):
        bid = f"block-{idx:02d}"
        blocks.append(
            {
                "id": bid,
                "name": bid,
                "description": "synthetic test block",
                "domain": "test",
                "domain_group": "test",
                "pdk": "nangate45",
                "tier": "small",
                "top": "top",
                "primary_clock": "clk",
                "instances": 100,
                "standard_cells": 100,
                "macros": 0,
                "io_pads": 0,
                "license": "Apache-2.0",
                "license_full": "Apache-2.0",
                "license_file": "licenses/lic.txt",
                "license_root": "pd",
                "resources": {"cpus": 2, "memory_mb": 2048, "storage_mb": 2048},
            }
        )
        for goal in objectives:
            tid = f"{bid}-{goal}"
            tdir = pd_dir / "tasks" / tid
            (tdir / "environment" / "workspace").mkdir(parents=True)
            (tdir / "tests").mkdir(parents=True)

            (tdir / "task.toml").write_text(
                f'[task]\nname = "standardmachines/{tid}"\nversion = "{release}"\n\n'
                f'[metadata]\ntask_id = "{tid}"\nroute_recipe = "route.sh"\n'
                f'grading_mode = "hosted_api"\n\n'
                f"[environment]\ncpus = 2\nmemory_mb = 2048\nstorage_mb = 2048\n",
                encoding="utf-8",
            )
            (tdir / "environment" / "Dockerfile").write_text(
                f"FROM {_AGENT_IMAGE}\n", encoding="utf-8"
            )
            op_point = (
                {"target_period_fs": 1_000_000}
                if goal in ("area", "power")
                else {"nominal_period_fs": 1_000_000}
            )
            (tdir / "environment" / "workspace" / "objective.json").write_text(
                json.dumps(
                    {
                        "design_id": bid,
                        "platform": "nangate45",
                        "primary_clock": "clk",
                        "top": "top",
                        "objective": goal,
                        "operating_point": op_point,
                        "inputs": {"routing_recipes": ["route.sh"]},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (tdir / "environment" / "workspace" / "route.sh").write_text(
                "#!/bin/sh\nexit 0\n", encoding="utf-8"
            )
            os.chmod(tdir / "environment" / "workspace" / "route.sh", 0o755)
            (tdir / "tests" / "test.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(tdir / "tests" / "test.sh", 0o755)
            (tdir / "blobs.json").write_text(
                json.dumps({"schema_version": 1, "files": []}) + "\n", encoding="utf-8"
            )

            sealed_rel_paths = (
                "environment/Dockerfile",
                "environment/workspace/objective.json",
                "environment/workspace/route.sh",
                "task.toml",
                "tests/test.sh",
            )
            manifest_files = []
            for rel in sealed_rel_paths:
                p = tdir / rel
                mode = p.lstat().st_mode & 0o777
                manifest_files.append(
                    {
                        "path": rel,
                        "digest": "sha256:" + _sha256(p),
                        "size": p.stat().st_size,
                        "mode": mode,
                        "executable": mode == 0o755,
                    }
                )
            manifest: dict[str, object] = {
                "export_id": _UNSEALED_DIGEST,
                "family": tid,
                "grading_mode": "hosted_api",
                "environment_commit": env_commit,
                "files": manifest_files,
            }
            export_id = "sha256:" + hashlib.sha256(_canonical_json(manifest)).hexdigest()
            manifest["export_id"] = export_id
            (tdir / "harbor-portable.json").write_bytes(_canonical_json(manifest) + b"\n")
            (tdir / "presentation.json").write_text(
                json.dumps({"export_id": export_id}) + "\n", encoding="utf-8"
            )

            index_tasks.append(
                {
                    "task_id": tid,
                    "block_id": bid,
                    "objective": goal,
                    "pdk": "nangate45",
                    "tier": "small",
                    "export_id": export_id,
                    "route_recipe": "route.sh",
                    "default_period_fs": 1_000_000,
                    "target_period_fs": 1_000_000,
                    "blob_count": 0,
                    "logical_blob_bytes": 0,
                    "max_artifact_bytes": 1_073_741_824,
                    "task_input_sha256": "sha256:" + "2" * 64,
                }
            )

    index_doc = {
        "release": release,
        "suite": "frontierchip-pd",
        "schema_version": 2,
        "profile": "hosted-public",
        "environment_commit": env_commit,
        "images": {"agent": _AGENT_IMAGE, "platform": "linux/amd64"},
        "blob_store": {
            "logical_bytes": 0,
            "stored_bytes": 0,
            "unique_blobs": 0,
            "dedup_ratio": 0.0,
        },
        "summary": {
            "blocks": len(blocks),
            "tasks": len(index_tasks),
            "objectives": len(objectives),
            "pdks": {"nangate45": len(blocks)},
            "tiers": {"small": len(blocks)},
        },
        "blocks": blocks,
        "tasks": index_tasks,
    }
    (pd_dir / "index.json").write_text(json.dumps(index_doc, indent=2) + "\n", encoding="utf-8")

    # Compute pd/SHA256SUMS for every file under pd/ except pd/SHA256SUMS itself.
    pd_lines: list[str] = []
    for path in sorted(p for p in pd_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(pd_dir).as_posix()
        pd_lines.append(f"{_sha256(path)}  {rel}\n")
    (pd_dir / "SHA256SUMS").write_text("".join(pd_lines), encoding="utf-8")

    # Write shared operator files at repo root and compute root SHA256SUMS.
    root_lines: list[str] = []
    for name in _SHARED_FILES:
        dest = root / name
        if name != "pd/SHA256SUMS":
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(f"stub {name}\n", encoding="utf-8")
        os.chmod(dest, 0o644)
        root_lines.append(f"{_sha256(dest)}  {name}\n")
    (root / "SHA256SUMS").write_text("".join(root_lines), encoding="utf-8")
    return root


def _apply_umask_002_modes(root: Path) -> None:
    """Apply Ubuntu umask 002 modes (0664 regular files, 0775 dirs and executables)."""
    for path in [root, *root.rglob("*")]:
        mode = path.lstat().st_mode & 0o777
        if path.is_dir() or (mode & 0o111):
            os.chmod(path, 0o775)
        else:
            os.chmod(path, 0o664)


def _run_verify(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / "pd" / "scripts" / "verify.sh"), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def test_verify_sh_accepts_umask_002_default_and_preflight(tmp_path: Path) -> None:
    repo = _build_synthetic_repo(tmp_path / "repo")

    # Canonical 0644/0755 passes default and --preflight.
    assert _run_verify(repo).returncode == 0
    assert _run_verify(repo, "--preflight", "block-00-area").returncode == 0

    # Ubuntu umask 002 (0664 files, 0775 dirs & scripts) passes default, task, and --preflight!
    _apply_umask_002_modes(repo)
    res_default = _run_verify(repo)
    assert res_default.returncode == 0, res_default.stderr
    res_task = _run_verify(repo, "block-00-area")
    assert res_task.returncode == 0, res_task.stderr
    res_preflight = _run_verify(repo, "--preflight", "block-00-area")
    assert res_preflight.returncode == 0, res_preflight.stderr


@pytest.mark.parametrize("mode_args", [(), ("block-00-area",), ("--preflight", "block-00-area")])
def test_verify_sh_rejects_world_write_and_wrong_exec_bits(
    tmp_path: Path, mode_args: tuple[str, ...]
) -> None:
    repo = _build_synthetic_repo(tmp_path / "repo")
    _apply_umask_002_modes(repo)

    task_toml = repo / "pd" / "tasks" / "block-00-area" / "task.toml"
    test_sh = repo / "pd" / "tasks" / "block-00-area" / "tests" / "test.sh"
    task_dir = repo / "pd" / "tasks" / "block-00-area"
    readme = repo / "README.md"

    # World-write 0666 on task file rejected.
    os.chmod(task_toml, 0o666)
    res = _run_verify(repo, *mode_args)
    assert res.returncode == 1
    assert "noncanonical mode" in res.stderr or "mode mismatch" in res.stderr
    os.chmod(task_toml, 0o664)

    # World-write 0666 on shared operator file rejected.
    os.chmod(readme, 0o666)
    res_op = _run_verify(repo, *mode_args)
    assert res_op.returncode == 1
    assert "noncanonical mode" in res_op.stderr
    os.chmod(readme, 0o664)

    # World-write 0777 on executable script rejected.
    os.chmod(test_sh, 0o777)
    res_exec = _run_verify(repo, *mode_args)
    assert res_exec.returncode == 1
    assert "noncanonical mode" in res_exec.stderr or "mode mismatch" in res_exec.stderr
    os.chmod(test_sh, 0o775)

    # World-write 0777 on directory rejected.
    os.chmod(task_dir, 0o777)
    res_dir = _run_verify(repo, *mode_args)
    assert res_dir.returncode == 1
    assert "noncanonical mode" in res_dir.stderr
    os.chmod(task_dir, 0o775)

    # Wrong execute bit: 0775 on non-executable task.toml rejected.
    os.chmod(task_toml, 0o775)
    res_wrong_exec = _run_verify(repo, *mode_args)
    assert res_wrong_exec.returncode == 1
    assert "mode mismatch" in res_wrong_exec.stderr
    os.chmod(task_toml, 0o664)

    # Missing execute bit: 0664 on executable tests/test.sh rejected.
    os.chmod(test_sh, 0o664)
    res_no_exec = _run_verify(repo, *mode_args)
    assert res_no_exec.returncode == 1
    assert "mode mismatch" in res_no_exec.stderr
    os.chmod(test_sh, 0o775)


def test_verify_sh_v15_edap_only_passes_and_rejects_mismatched_objectives(tmp_path: Path) -> None:
    repo_v15 = _build_synthetic_repo(tmp_path / "repo_v15", release="1.5.0", objectives=("edap",))
    res = _run_verify(repo_v15)
    assert res.returncode == 0, res.stderr
    assert "across 30 task(s)" in res.stdout

    # v1.5 must reject a 4-objective tree (fail-closed).
    repo_v15_four = _build_synthetic_repo(
        tmp_path / "repo_v15_four", release="1.5.0", objectives=_OBJECTIVES
    )
    res_four = _run_verify(repo_v15_four)
    assert res_four.returncode == 1
    assert "1 objective(s) (edap)" in res_four.stderr

    # Pre-v1.5 (e.g. 1.2.1) must STILL reject an EDAP-only tree (fail-closed).
    repo_v12_edap = _build_synthetic_repo(
        tmp_path / "repo_v12_edap", release="1.2.1", objectives=("edap",)
    )
    res_v12 = _run_verify(repo_v12_edap)
    assert res_v12.returncode == 1
    assert "4 objective(s)" in res_v12.stderr

    # Unknown / malformed release must fail closed.
    repo_bad_rel = _build_synthetic_repo(
        tmp_path / "repo_bad_rel", release="1.9.0", objectives=("edap",)
    )
    res_bad = _run_verify(repo_bad_rel)
    assert res_bad.returncode == 1
    assert "unsupported or invalid release version" in res_bad.stderr
