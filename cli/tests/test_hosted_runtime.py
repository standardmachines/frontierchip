from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

import pytest

from frontierchip.artifacts import _is_no_submission_verdict
from frontierchip.contract import CURRENT_RELEASE, PENDING_SUBMISSION_SCHEMA

REPO_ROOT = Path(__file__).resolve().parents[2]
PD_TASKS = REPO_ROOT / "pd" / "tasks"
RELEASE = (REPO_ROOT / "pd" / "RELEASE").read_text(encoding="utf-8").strip()


def _make_routed_archive(
    *,
    members: list[tuple[str, bytes]],
) -> bytes:
    buf = io.BytesIO()
    with (
        gzip.GzipFile("", "wb", fileobj=buf, mtime=0, compresslevel=1) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _write_handoff(
    handoff: Path,
    payload: bytes | None,
    *,
    sequence: int | None = 1,
    override_sha: str | None = None,
    override_tar_bytes: int | None = None,
    checkpoint_override: object = ...,
) -> None:
    handoff.mkdir(parents=True, exist_ok=True)
    tree = handoff / "tree.tar"
    if payload is None:
        tree.write_bytes(b"")
        doc = {"schema_version": 2, "tar_bytes": 0, "checkpoint": None}
    else:
        tree.write_bytes(payload)
        digest = override_sha or hashlib.sha256(payload).hexdigest()
        ckpt = (
            {"sequence": sequence, "sha256": digest}
            if checkpoint_override is ...
            else checkpoint_override
        )
        doc = {
            "schema_version": 2,
            "tar_bytes": len(payload) if override_tar_bytes is None else override_tar_bytes,
            "checkpoint": ckpt,
        }
    (handoff / "collected.json").write_text(json.dumps(doc) + "\n", encoding="utf-8")


def _run_test_sh(
    task_id: str,
    handoff: Path,
    verifier_dir: Path,
    *,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    script = PD_TASKS / task_id / "tests" / "test.sh"
    env = os.environ.copy()
    env.pop("FC_API_KEY", None)
    env.pop("FC_ALLOW_INLINE_SUBMIT", None)
    env.pop("FC_CLOCK_PERIOD_PS", None)
    env["FC_HANDOFF_DIR"] = str(handoff)
    env["FC_VERIFIER_DIR"] = str(verifier_dir)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["bash", str(script)],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )


def test_hosted_test_sh_four_status_states_variable_period(tmp_path: Path) -> None:
    task_id = "opencores-jpeg-encoder-fmax"

    # 1. Valid submission -> awaiting_grading, pending_submission staged, no reward files, exit 0.
    h_valid, v_valid = tmp_path / "h_valid", tmp_path / "v_valid"
    archive = _make_routed_archive(
        members=[("period_ps", b"5000\n"), ("routed.odb", b"fake-odb-bytes")]
    )
    _write_handoff(h_valid, archive, sequence=3)
    res = _run_test_sh(task_id, h_valid, v_valid)
    assert res.returncode == 0, res.stderr
    assert not (v_valid / "reward.txt").exists()
    assert not (v_valid / "reward.json").exists()
    assert not (v_valid / "fc-verdict.json").exists()
    manifest = json.loads((v_valid / "pending_submission/submission_manifest.json").read_text())
    assert manifest["schema_version"] == PENDING_SUBMISSION_SCHEMA
    assert manifest["release_version"] == RELEASE == CURRENT_RELEASE
    assert manifest["task_id"] == task_id
    assert manifest["clock_period_ps"] == 5000
    status = json.loads((v_valid / "fc-status.json").read_text())
    assert status["state"] == "awaiting_grading"
    assert status["checkpoint_sequence"] == 3
    assert status["period_ps"] == 5000
    assert status["artifact_sha256"] == manifest["artifact_sha256"]

    # 2. No submission -> 0.0 + no_submission, exit 0.
    h_none, v_none = tmp_path / "h_none", tmp_path / "v_none"
    _write_handoff(h_none, None)
    res = _run_test_sh(task_id, h_none, v_none)
    assert res.returncode == 0, res.stderr
    assert (v_none / "reward.txt").read_text() == "0.0\n"
    assert json.loads((v_none / "reward.json").read_text()) == {"reward": 0.0}
    assert _is_no_submission_verdict(v_none / "fc-verdict.json")
    status = json.loads((v_none / "fc-status.json").read_text())
    assert status["state"] == "no_submission"
    assert status["reason"] == "handoff_no_submission"

    # 3. Policy rejections -> 0.0 + rejected_submission, no pending_submission, exit 0.
    bad_cases = [
        ("missing_period", _make_routed_archive(members=[("routed.odb", b"odb")])),
        ("missing_odb", _make_routed_archive(members=[("period_ps", b"5000\n")])),
        (
            "empty_odb",
            _make_routed_archive(members=[("period_ps", b"5000\n"), ("routed.odb", b"")]),
        ),
        (
            "foreign_member",
            _make_routed_archive(
                members=[("period_ps", b"5000\n"), ("evil.sh", b"echo hi"), ("routed.odb", b"odb")]
            ),
        ),
        ("corrupt_gzip", b"not-a-valid-tar-or-gzip-stream"),
    ]
    for label, payload in bad_cases:
        hb, vb = tmp_path / f"h_{label}", tmp_path / f"v_{label}"
        _write_handoff(hb, payload, sequence=2)
        res = _run_test_sh(task_id, hb, vb)
        assert res.returncode == 0, f"{label}: {res.stderr}"
        assert (vb / "reward.txt").read_text() == "0.0\n"
        assert json.loads((vb / "reward.json").read_text()) == {"reward": 0.0}
        assert _is_no_submission_verdict(vb / "fc-verdict.json")
        assert not (vb / "pending_submission").exists()
        st = json.loads((vb / "fc-status.json").read_text())
        assert st["state"] == "rejected_submission", label
        assert st["reason"] == "handoff_checkpoint_invalid", label
        assert st["checkpoint_sequence"] == 2

    # 4. Infrastructure failures -> no reward files, fc-status=infra_error, exit 1.
    h_missing, v_missing = tmp_path / "h_missing", tmp_path / "v_missing"
    h_missing.mkdir()
    res = _run_test_sh(task_id, h_missing, v_missing)
    assert res.returncode == 1
    assert not (v_missing / "reward.txt").exists()
    assert not (v_missing / "reward.json").exists()
    assert json.loads((v_missing / "fc-status.json").read_text())["state"] == "infra_error"

    h_tamper, v_tamper = tmp_path / "h_tamper", tmp_path / "v_tamper"
    _write_handoff(h_tamper, archive, sequence=1, override_sha="0" * 64)
    res = _run_test_sh(task_id, h_tamper, v_tamper)
    assert res.returncode == 1
    assert not (v_tamper / "reward.txt").exists()
    st = json.loads((v_tamper / "fc-status.json").read_text())
    assert st["state"] == "infra_error"
    assert "digest mismatch" in st["reason"]


def test_hosted_test_sh_rejects_period_on_fixed_period_task(tmp_path: Path) -> None:
    task_id = "opencores-jpeg-encoder-area"
    hb, vb = tmp_path / "h_fixed_bad", tmp_path / "v_fixed_bad"
    archive = _make_routed_archive(
        members=[("period_ps", b"5000\n"), ("routed.odb", b"fake-odb-bytes")]
    )
    _write_handoff(hb, archive, sequence=1)
    res = _run_test_sh(task_id, hb, vb)
    assert res.returncode == 0, res.stderr
    assert (vb / "reward.txt").read_text() == "0.0\n"
    st = json.loads((vb / "fc-status.json").read_text())
    assert st["state"] == "rejected_submission"
    assert "fixed-period" in st["detail"]


def test_episode_py_period_ps_propagation_and_fixed_rejection(tmp_path: Path) -> None:
    # Build a tiny workspace with a dummy openroad binary and route script.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_or = bin_dir / "openroad"
    fake_or.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_or.chmod(0o755)

    ws = tmp_path / "ws"
    (ws / "example-routes").mkdir(parents=True)
    (ws / "objective.json").write_text(
        json.dumps({"design_id": "opencores-jpeg-encoder"}) + "\n", encoding="utf-8"
    )
    (ws / "example-routes/openroad.sh").write_text(
        '#!/bin/bash\nprintf "%s\\n" "${FC_PRIMARY_PERIOD_PS:-unset}" > period_seen.txt\n'
        'printf "odb-%s" "${FC_PRIMARY_PERIOD_PS:-unset}" > routed.odb\n',
        encoding="utf-8",
    )
    (ws / "example-routes/openroad.sh").chmod(0o755)

    base_env = os.environ.copy()
    base_env["PATH"] = f"{bin_dir}:{base_env.get('PATH', '')}"
    base_env.pop("PERIOD_PS", None)
    base_env.pop("FC_PRIMARY_PERIOD_PS", None)

    # Variable-period task propagates PERIOD_PS -> FC_PRIMARY_PERIOD_PS.
    fmax_ep = PD_TASKS / "opencores-jpeg-encoder-fmax" / "environment" / "episode.py"
    env_ok = {**base_env, "PERIOD_PS": "4321"}
    res = subprocess.run(
        [sys.executable, str(fmax_ep), "route"],
        cwd=ws,
        env=env_ok,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    assert (ws / "period_seen.txt").read_text().strip() == "4321"

    # Conflicting PERIOD_PS and FC_PRIMARY_PERIOD_PS fails clearly.
    env_mismatch = {**base_env, "PERIOD_PS": "4321", "FC_PRIMARY_PERIOD_PS": "9999"}
    res = subprocess.run(
        [sys.executable, str(fmax_ep), "route"],
        cwd=ws,
        env=env_mismatch,
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "disagrees" in res.stderr

    # Fixed-period task rejects PERIOD_PS clearly.
    area_ep = PD_TASKS / "opencores-jpeg-encoder-area" / "environment" / "episode.py"
    res = subprocess.run(
        [sys.executable, str(area_ep), "route"],
        cwd=ws,
        env=env_ok,
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "fixed clock period" in res.stderr


@pytest.mark.parametrize("task_id", ["opencores-jpeg-encoder-area", "opencores-jpeg-encoder-fmax"])
def test_harness_invariants_on_sample_tasks(task_id: str) -> None:
    td = PD_TASKS / task_id
    toml = tomllib.loads((td / "task.toml").read_text(encoding="utf-8"))
    assert toml["task"]["version"] == RELEASE
    assert toml["metadata"]["submission_max_bytes"] == 4 << 30
    assert toml["metadata"]["submission_archive_max_bytes"] == 512 << 20
    collect_cmd = toml["verifier"]["collect"][0]["command"]
    assert '_record("committed")' not in collect_cmd
    assert '_record("latest")' in collect_cmd

    dc = json.loads((td / "environment/docker-compose.yaml").read_text(encoding="utf-8"))
    main = dc["services"]["main"]
    assert main["cap_drop"] == ["ALL"]
    assert main["cap_add"] == ["DAC_READ_SEARCH", "KILL", "SETGID", "SETUID"]

    submit_text = (td / "environment/submit").read_text(encoding="utf-8")
    assert "SO_PEERCRED" in submit_text
    assert "remaining compressed budget" in submit_text
    assert '_record("committed")' not in submit_text
    assert stat.S_IMODE((td / "environment/submit").stat().st_mode) == 0o755

    rh_text = (td / "environment/routed-history.py").read_text(encoding="utf-8")
    assert '_record("committed")' not in rh_text
    assert '_record("latest")' in rh_text
