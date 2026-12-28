"""Mutation-resistant negative security tests for frontierchip.cli and summarize."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from frontierchip.cli import _try_reuse_existing_receipt, _verified_submission_view, main
from frontierchip.contract import (
    FAKE_DEV_VERIFIER_DIGEST,
    OBJECTIVES,
    PENDING_SUBMISSION_SCHEMA,
    PUBLIC_TASK_COUNTS,
    RECEIPT_VERSION,
    RUN_CERTIFICATE_VERSION,
)
from frontierchip.crypto import (
    ReceiptVerificationError,
    VerifyingKeyEntry,
    canonical_json_bytes,
    sha256_prefixed,
    signing_input_bytes,
)
from frontierchip.summarize import SummarizeError, summarize_receipts_dir

_DIGEST_A = "sha256:" + "a" * 64
_DIGEST_B = "sha256:" + "b" * 64
_ARTIFACT_SHA = "sha256:" + "c" * 64
_RUN_ID = "run_0123456789abcdef0123456789abcdef"


def _make_keypair(key_id: str = "fc-ed25519-cli-1") -> tuple[Ed25519PrivateKey, VerifyingKeyEntry]:
    priv = Ed25519PrivateKey.generate()
    pub_raw = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return priv, VerifyingKeyEntry(
        key_id=key_id,
        public_key_b64=base64.b64encode(pub_raw).decode("ascii"),
        algorithm="Ed25519",
        status="active",
        created_at="2026-12-01T00:00:00Z",
    )


def _sign(
    priv: Ed25519PrivateKey, key_id: str, kind: str, payload: dict[str, Any]
) -> dict[str, Any]:
    sig = priv.sign(signing_input_bytes(kind, payload))
    return {
        "payload": payload,
        "signature": {
            "algorithm": "Ed25519",
            "key_id": key_id,
            "signature_b64": base64.b64encode(sig).decode("ascii"),
        },
    }


def _receipt_payload(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "receipt_version": RECEIPT_VERSION,
        "receipt_id": "rcpt_0123456789abcdef0123456789abcdef",
        "submission_id": "sub_0123456789abcdef0123456789abcdef",
        "run_id": _RUN_ID,
        "attempt_id": "att_1",
        "org_id": "org_alpha",
        "model_label": "model-a",
        "task_id": "basilisk-digital-area",
        "block_id": "basilisk-digital",
        "objective": "area",
        "split": "public",
        "artifact_sha256": _ARTIFACT_SHA,
        "artifact_bytes": 100,
        "clock_period_ps": None,
        "dedup_hit": False,
        "passed": True,
        "failed_gate": None,
        "score_ticks": 700,
        "score": 0.7,
        "points": 70.0,
        "metrics": {"die_area_um2": 10000.0, "fmax_mhz": 250.0, "power_mw": 8.0},
        "verifier_digest": _DIGEST_A,
        "release_version": "1.1.0",
        "benchmark_release": "1.1.0",
        "task_corpus_version": "pd-tasks/1.1.0",
        "judge_version": "judge/1.1.0",
        "compat_profile": "strict",
        "legacy_compat_flags_active": [],
        "issued_at": "2026-12-18T10:00:00Z",
    }
    base.update(overrides)
    return base


def _make_tar_gz(path: Path, entries: list[tuple[str, bytes]]) -> Path:
    with (
        path.open("wb") as raw_out,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def _cert_from_receipts(
    receipts: list[dict[str, Any]],
    *,
    certification_class: str = "official",
    single_attempt_policy: bool = True,
    private_15_summary: dict[str, Any] | None = None,
    split: str = "public",
    **overrides: Any,
) -> dict[str, Any]:
    pub = [r for r in receipts if r["split"] == "public"]
    digests = [
        {
            "task_id": r["task_id"],
            "receipt_sha256": sha256_prefixed(canonical_json_bytes(r)),
            "passed": r["passed"],
            "score_ticks": r["score_ticks"],
            "score": r["score"],
        }
        for r in sorted(pub, key=lambda item: item["task_id"])
    ]
    per_obj: dict[str, dict[str, Any]] = {}
    for obj in OBJECTIVES:
        items = [r for r in receipts if r["objective"] == obj]
        if items:
            ms = round(sum(float(r["score"]) for r in items) / len(items), 6)
            per_obj[obj] = {
                "task_count": len(items),
                "passed_count": sum(1 for r in items if r["passed"]),
                "mean_score": ms,
                "mean_points": round(ms * 100.0, 2),
            }
    task_count = len(pub) + (private_15_summary["task_count"] if private_15_summary else 0)
    passed_count = sum(1 for r in pub if r["passed"]) + (
        private_15_summary["passed_count"] if private_15_summary else 0
    )
    pub_mean = round(sum(float(r["score"]) for r in pub) / len(pub), 6)
    if private_15_summary:
        all_mean = round(
            (
                sum(float(r["score"]) for r in pub)
                + private_15_summary["mean_score"] * private_15_summary["task_count"]
            )
            / task_count,
            6,
        )
    else:
        all_mean = pub_mean
    first = pub[0]
    roster_sha = sha256_prefixed("\n".join(sorted(r["task_id"] for r in pub)).encode("utf-8"))
    base: dict[str, Any] = {
        "certificate_version": RUN_CERTIFICATE_VERSION,
        "certificate_id": "cert_0123456789abcdef0123456789abcdef",
        "run_id": first["run_id"],
        "org_id": first["org_id"],
        "org_tier": "official-eval" if certification_class == "official" else "community",
        "certification_class": certification_class,
        "model_label": first["model_label"],
        "split": split,
        "single_attempt_policy": single_attempt_policy,
        "run_created_at": "2026-12-18T09:00:00Z",
        "dedup_hit_count": 0,
        "prior_org_submissions_on_run_tasks": 0,
        "org_run_count": 1,
        "total_attempts": task_count,
        "max_attempts_per_task": 1,
        "roster_sha256": roster_sha,
        "operator_voided_count": 0,
        "task_count": task_count,
        "passed_count": passed_count,
        "mean_score": all_mean,
        "mean_points": round(all_mean * 100.0, 2),
        "public_30_mean_score": pub_mean,
        "public_30_mean_points": round(pub_mean * 100.0, 2),
        "per_objective": per_obj,
        "receipt_digests": digests,
        "private_15_summary": private_15_summary,
        "verifier_digest": first["verifier_digest"],
        "release_version": first["release_version"],
        "benchmark_release": first.get("benchmark_release"),
        "task_corpus_version": first.get("task_corpus_version"),
        "judge_version": first.get("judge_version"),
        "compat_profile": first.get("compat_profile"),
        "legacy_compat_flags_active": first.get("legacy_compat_flags_active", []),
        "issued_at": "2026-12-18T10:10:00Z",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# cli.py negative security tests + Finding #5 isolation & temp cleanup
# ---------------------------------------------------------------------------


def test_cached_receipt_reuse_binding_rejects_mismatches(tmp_path: Path) -> None:
    from frontierchip.artifacts import SubmissionCandidate

    priv, key = _make_keypair()
    receipt_path = tmp_path / "basilisk-digital-area.receipt.json"
    payload = _receipt_payload(
        org_id="org_alpha",
        verifier_digest=_DIGEST_A,
        artifact_sha256=_ARTIFACT_SHA,
        run_id=_RUN_ID,
        clock_period_ps=None,
    )
    signed = _sign(priv, key.key_id, "receipt", payload)
    receipt_path.write_text(json.dumps(signed), encoding="utf-8")

    cand = SubmissionCandidate(
        task_id="basilisk-digital-area",
        artifact_path=tmp_path / "routed.odb",
        clock_period_ps=None,
        attempt_id="att_1",
        model_label="model-a",
        trial_dir=None,
        receipt_path=receipt_path,
        source_kind="single_file",
    )

    # Positive control: exact binding reuses cached receipt.
    reused = _try_reuse_existing_receipt(
        cand,
        _ARTIFACT_SHA,
        verifying_keys=[key],
        run_id=_RUN_ID,
        expected_org_id="org_alpha",
        expected_verifier_digest=_DIGEST_A,
    )
    assert reused is not None
    assert reused["resumed_from_receipt"] is True

    # Negative binding checks: any single mismatch must refuse reuse.
    assert (
        _try_reuse_existing_receipt(
            cand,
            _ARTIFACT_SHA,
            verifying_keys=[key],
            run_id=_RUN_ID,
            expected_org_id="org_other",
            expected_verifier_digest=_DIGEST_A,
        )
        is None
    )
    assert (
        _try_reuse_existing_receipt(
            cand,
            _ARTIFACT_SHA,
            verifying_keys=[key],
            run_id=_RUN_ID,
            expected_org_id="org_alpha",
            expected_verifier_digest=_DIGEST_B,
        )
        is None
    )
    assert (
        _try_reuse_existing_receipt(
            cand,
            "sha256:" + "d" * 64,
            verifying_keys=[key],
            run_id=_RUN_ID,
            expected_org_id="org_alpha",
            expected_verifier_digest=_DIGEST_A,
        )
        is None
    )
    assert (
        _try_reuse_existing_receipt(
            cand,
            _ARTIFACT_SHA,
            verifying_keys=[key],
            run_id="run_" + "f" * 32,
            expected_org_id="org_alpha",
            expected_verifier_digest=_DIGEST_A,
        )
        is None
    )
    assert (
        _try_reuse_existing_receipt(
            cand,
            _ARTIFACT_SHA,
            verifying_keys=[key],
            run_id=None,
            expected_org_id="org_alpha",
            expected_verifier_digest=_DIGEST_A,
        )
        is None
    )

    # Symlinked cached receipt refused.
    sym_receipt = tmp_path / "sym.receipt.json"
    sym_receipt.symlink_to(receipt_path)
    sym_cand = SubmissionCandidate(**{**cand.__dict__, "receipt_path": sym_receipt})
    assert (
        _try_reuse_existing_receipt(
            sym_cand,
            _ARTIFACT_SHA,
            verifying_keys=[key],
            run_id=_RUN_ID,
            expected_org_id="org_alpha",
            expected_verifier_digest=_DIGEST_A,
        )
        is None
    )


def test_non_completed_submission_with_receipt_rejected() -> None:
    priv, key = _make_keypair()
    signed = _sign(priv, key.key_id, "receipt", _receipt_payload())
    for status in ("failed", "queued", "running"):
        with pytest.raises(ReceiptVerificationError, match="unexpectedly carried a receipt"):
            _verified_submission_view(
                {"submission_id": "sub_1", "status": status, "receipt": signed},
                [key],
                pinned=True,
            )


def test_submit_rejects_manifest_sha256_and_byte_mismatch(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _priv, key = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))

    init_called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal init_called
        if request.url.path == "/v1/meta":
            return httpx.Response(200, json={"certified_verifier_digest": _DIGEST_A})
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_alpha"})
        if request.url.path == "/v1/submissions/init":
            init_called = True
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)

    for case, manifest_sha, manifest_bytes, err_match in (
        ("bytes", "sha256:" + hashlib.sha256(b"ACTUAL").hexdigest(), 999, "byte size"),
        ("sha", "sha256:" + "0" * 64, 6, "sha256"),
    ):
        pending = tmp_path / f"pending_{case}"
        pending.mkdir()
        (pending / "routed.odb").write_bytes(b"ACTUAL")
        (pending / "submission_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": PENDING_SUBMISSION_SCHEMA,
                    "release_version": "1.2.1",
                    "task_id": "basilisk-digital-area",
                    "artifact_path": "routed.odb",
                    "artifact_sha256": manifest_sha,
                    "artifact_bytes": manifest_bytes,
                    "clock_period_ps": None,
                }
            ),
            encoding="utf-8",
        )
        rc = main(
            [
                "submit",
                str(pending),
                "--api-url",
                "http://testserver",
                "--api-key",
                "fc_test",
                "--json",
            ],
            transport=transport,
            upload_transport=transport,
        )
        assert rc == 1
        out = json.loads(capsys.readouterr().out)
        assert out["submitted_count"] == 0
        assert out["error_count"] == 1
        assert err_match in out["errors"][0]["error"]
    assert init_called is False


def test_finding5_empty_and_damaged_trials_isolated_with_temp_cleanup(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    priv, key = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))
    isolated_tmp = tmp_path / "tmp_work"
    isolated_tmp.mkdir()
    monkeypatch.setenv("TMPDIR", str(isolated_tmp))

    job = tmp_path / "harbor_job"

    # Trial 1: valid tree.tar with period_ps (forces repacked temp .tar.gz!).
    t1 = job / "01_valid_edap"
    (t1 / "artifacts" / "handoff").mkdir(parents=True)
    (t1 / "result.json").write_text(
        json.dumps({"task_id": "opencores-jpeg-encoder-edap", "attempt_id": "att_t1"}),
        encoding="utf-8",
    )
    t1_tar = _make_tar_gz(
        t1 / "artifacts" / "handoff" / "tree.tar",
        [("routed.odb", b"VALID-EDAP-ODB"), ("period_ps", b"1250\n")],
    )
    (t1 / "artifacts" / "handoff" / "collected.json").write_text(
        json.dumps(
            {
                "checkpoint": {"sha256": hashlib.sha256(t1_tar.read_bytes()).hexdigest()},
                "tar_bytes": t1_tar.stat().st_size,
            }
        ),
        encoding="utf-8",
    )

    # Trial 2: clean NO_SUBMISSION via collected.json tar_bytes=0.
    t2 = job / "02_empty_collected"
    (t2 / "artifacts" / "handoff").mkdir(parents=True)
    (t2 / "result.json").write_text(
        json.dumps({"task_id": "basilisk-digital-area", "attempt_id": "att_t2"}),
        encoding="utf-8",
    )
    (t2 / "artifacts" / "handoff" / "collected.json").write_text(
        json.dumps({"checkpoint": None, "tar_bytes": 0}),
        encoding="utf-8",
    )

    # Trial 3: clean NO_SUBMISSION via verifier/fc-verdict.json (no artifacts/handoff).
    t3 = job / "03_empty_verdict"
    (t3 / "verifier").mkdir(parents=True)
    (t3 / "result.json").write_text(
        json.dumps({"task_id": "basilisk-digital-power", "attempt_id": "att_t3"}),
        encoding="utf-8",
    )
    (t3 / "verifier" / "fc-verdict.json").write_text(
        json.dumps(
            {
                "failed_gate": "handoff",
                "passed": False,
                "receipt_id": None,
                "score": 0.0,
                "score_ticks": 0,
                "submission_id": None,
                "verifier_digest": None,
            }
        ),
        encoding="utf-8",
    )

    # Trial 4: damaged trial (collection_failed sentinel).
    t4 = job / "04_damaged"
    (t4 / "artifacts" / "handoff").mkdir(parents=True)
    (t4 / "result.json").write_text(
        json.dumps({"task_id": "cva6-core-area", "attempt_id": "att_t4"}),
        encoding="utf-8",
    )
    (t4 / "artifacts" / "handoff" / "collected.json").write_text(
        json.dumps({"checkpoint": "collection_failed", "tar_bytes": 0}),
        encoding="utf-8",
    )

    uploaded_payloads: dict[str, bytes] = {}
    sub_records: dict[str, dict[str, Any]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/meta":
            return httpx.Response(200, json={"certified_verifier_digest": _DIGEST_A})
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_alpha"})
        if request.method == "POST" and request.url.path == "/v1/submissions/init":
            body = json.loads(request.read().decode("utf-8"))
            sub_id = "sub_" + hashlib.sha256(body["task_id"].encode()).hexdigest()[:32]
            sub_records[sub_id] = body
            return httpx.Response(
                200,
                json={"submission_id": sub_id, "upload": {"method": "PUT", "url": f"/up/{sub_id}"}},
            )
        if request.method == "PUT" and request.url.path.startswith("/up/"):
            sub_id = request.url.path.rsplit("/", 1)[-1]
            uploaded_payloads[sub_id] = request.read()
            return httpx.Response(200)
        if request.method == "POST" and request.url.path.endswith("/finalize"):
            sub_id = request.url.path.split("/")[3]
            body = sub_records[sub_id]
            task_id = body["task_id"]
            block_id, objective = task_id.rsplit("-", 1)
            p = _receipt_payload(
                submission_id=sub_id,
                release_version="1.2.1",
                benchmark_release="1.2.1",
                task_corpus_version="pd-tasks/1.2.1",
                run_id=None,
                task_id=task_id,
                block_id=block_id,
                objective=objective,
                artifact_sha256=body["artifact_sha256"],
                artifact_bytes=body["artifact_bytes"],
                clock_period_ps=body["clock_period_ps"],
                score_ticks=810,
                score=0.81,
                points=81.0,
            )
            signed = _sign(priv, key.key_id, "receipt", p)
            return httpx.Response(
                200,
                json={
                    "submission_id": sub_id,
                    "task_id": task_id,
                    "status": "completed",
                    "passed": True,
                    "failed_gate": None,
                    "score_ticks": 810,
                    "score": 0.81,
                    "points": 81.0,
                    "metrics": p["metrics"],
                    "verifier_digest": _DIGEST_A,
                    "receipt": signed,
                },
            )
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)
    rc = main(
        [
            "submit",
            str(job),
            "--release",
            "1.2.1",
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    # Valid trial 1 WAS submitted despite empty trials 2/3 and damaged trial 4.
    # Exit code is 1 solely because of damaged trial 4.
    assert rc == 1
    out = json.loads(capsys.readouterr().out)
    assert out["submitted_count"] == 1
    assert out["submissions"][0]["task_id"] == "opencores-jpeg-encoder-edap"
    assert out["skipped_count"] == 2
    assert {s["task_id"] for s in out["skipped"]} == {
        "basilisk-digital-area",
        "basilisk-digital-power",
    }
    assert all(s["reason"] == "no_submission" and s["score"] == 0.0 for s in out["skipped"])
    assert out["error_count"] == 1
    assert out["errors"][0]["task_id"] == "cva6-core-area"
    assert "collection_failed" in out["errors"][0]["error"]
    # Zero leaked temp repacked archives.
    assert list(isolated_tmp.glob("frontierchip-handoff-*.tar.gz")) == []

    # Remove damaged trial 4 -> pure valid + NO_SUBMISSION job exits 0!
    import shutil

    shutil.rmtree(t4)
    rc_ok = main(
        [
            "submit",
            str(job),
            "--release",
            "1.2.1",
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc_ok == 0
    out_ok = json.loads(capsys.readouterr().out)
    assert out_ok["submitted_count"] == 1
    assert out_ok["skipped_count"] == 2
    assert out_ok["error_count"] == 0
    assert list(isolated_tmp.glob("frontierchip-handoff-*.tar.gz")) == []

    # Single NO_SUBMISSION trial submitted directly exits 0 without touching API.
    def fail_transport(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("API should not be called when only NO_SUBMISSION trials exist")

    rc_single_empty = main(
        [
            "submit",
            str(t2),
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test",
            "--json",
        ],
        transport=httpx.MockTransport(fail_transport),
    )
    assert rc_single_empty == 0
    out_empty = json.loads(capsys.readouterr().out)
    assert out_empty["submitted_count"] == 0
    assert out_empty["skipped_count"] == 1
    assert out_empty["error_count"] == 0

    # Failure AFTER discovery (--concurrency 0) still cleans up repacked temp archive!
    rc_bad_conc = main(
        [
            "submit",
            str(t1),
            "--concurrency",
            "0",
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test",
        ],
        transport=httpx.MockTransport(fail_transport),
    )
    assert rc_bad_conc == 1
    assert list(isolated_tmp.glob("frontierchip-handoff-*.tar.gz")) == []


# ---------------------------------------------------------------------------
# summarize.py negative security tests
# ---------------------------------------------------------------------------


def test_summarize_rejects_symlinks_and_mixed_metadata(tmp_path: Path) -> None:
    priv, key = _make_keypair()

    # Symlinked receipts_dir rejected.
    real_dir = tmp_path / "real_dir"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_dir"
    sym_dir.symlink_to(real_dir)
    with pytest.raises(SummarizeError, match="must be a real directory"):
        summarize_receipts_dir(sym_dir, [key])

    # Symlinked receipt.json inside dir rejected.
    r1 = _receipt_payload(task_id="block-00-area", block_id="block-00", objective="area")
    outside = tmp_path / "outside.receipt.json"
    outside.write_text(json.dumps(_sign(priv, key.key_id, "receipt", r1)), encoding="utf-8")
    (real_dir / "block-00-area.receipt.json").symlink_to(outside)
    with pytest.raises(SummarizeError, match="symlinked receipt"):
        summarize_receipts_dir(real_dir, [key])

    # Mixed verifier_digest / release_version / benchmark_release / compat_profile rejected.
    for field, val_b, match in (
        ("verifier_digest", _DIGEST_B, "multiple verifier digests"),
        ("release_version", "1.1.1", "multiple release versions"),
        ("benchmark_release", "1.1.1", "multiple benchmark_release"),
        ("judge_version", "judge/1.1.1", "multiple judge_version"),
    ):
        d = tmp_path / f"mix_{field}"
        d.mkdir()
        p1 = _receipt_payload(task_id="block-00-area", block_id="block-00", objective="area")
        p2 = _receipt_payload(
            task_id="block-00-power", block_id="block-00", objective="power", **{field: val_b}
        )
        (d / "a.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", p1)), encoding="utf-8"
        )
        (d / "b.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", p2)), encoding="utf-8"
        )
        with pytest.raises(SummarizeError, match=match):
            summarize_receipts_dir(d, [key])

    # Mixed compat_profile (valid 1.0.0-regraded strict vs v1.0-compat).
    d_compat = tmp_path / "mix_compat"
    d_compat.mkdir()
    p1 = _receipt_payload(
        task_id="block-00-area",
        block_id="block-00",
        objective="area",
        release_version="1.0.0-regraded",
        benchmark_release="1.0.0-regraded",
        task_corpus_version="pd-tasks/1.0.0",
        compat_profile="strict",
    )
    p2 = _receipt_payload(
        task_id="block-00-power",
        block_id="block-00",
        objective="power",
        release_version="1.0.0-regraded",
        benchmark_release="1.0.0-regraded",
        task_corpus_version="pd-tasks/1.0.0",
        compat_profile="v1.0-compat",
    )
    (d_compat / "a.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", p1)), encoding="utf-8"
    )
    (d_compat / "b.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", p2)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match="multiple compat_profile"):
        summarize_receipts_dir(d_compat, [key])


def test_summarize_strict_gates_and_cert_receipt_mismatch(tmp_path: Path) -> None:
    priv, key = _make_keypair()

    # Build a full receipt set to test every --strict gate in isolation.
    def _write_full_dir(
        name: str,
        *,
        count: int = PUBLIC_TASK_COUNTS["1.1"],
        receipt_overrides: dict[int, dict[str, Any]] | None = None,
        all_receipt_overrides: dict[str, Any] | None = None,
        write_cert: bool = True,
        cert_overrides: dict[str, Any] | None = None,
    ) -> Path:
        d = tmp_path / name
        d.mkdir()
        receipts: list[dict[str, Any]] = []
        for idx in range(count):
            obj = OBJECTIVES[idx % len(OBJECTIVES)]
            block = f"block-{idx // len(OBJECTIVES):02d}"
            tid = f"{block}-{obj}"
            ov: dict[str, Any] = {
                "task_id": tid,
                "block_id": block,
                "objective": obj,
                "clock_period_ps": 1200 if obj in ("edap", "fmax") else None,
            }
            if all_receipt_overrides:
                ov.update(all_receipt_overrides)
            if receipt_overrides and idx in receipt_overrides:
                ov.update(receipt_overrides[idx])
            p = _receipt_payload(**ov)
            receipts.append(p)
            (d / f"{tid}.receipt.json").write_text(
                json.dumps(_sign(priv, key.key_id, "receipt", p)), encoding="utf-8"
            )
        if write_cert:
            cp = _cert_from_receipts(receipts, **(cert_overrides or {}))
            (d / "run_certificate.json").write_text(
                json.dumps(_sign(priv, key.key_id, "run_certificate", cp)), encoding="utf-8"
            )
        return d

    # Positive control: a complete official run passes --strict!
    ok_dir = _write_full_dir("ok_strict")
    res = summarize_receipts_dir(ok_dir, [key], strict=True, pinned=True, n_boot=50)
    assert res["mode"] == "certified_official"
    assert res["complete"] is True

    # --strict gate 1: multiple org_ids.
    d_org = _write_full_dir(
        "strict_org", receipt_overrides={1: {"org_id": "org_beta"}}, write_cert=False
    )
    with pytest.raises(SummarizeError, match="single org_id"):
        summarize_receipts_dir(d_org, [key], strict=True)

    # --strict gate 2: multiple model_labels.
    d_model = _write_full_dir(
        "strict_model", receipt_overrides={1: {"model_label": "model-b"}}, write_cert=False
    )
    with pytest.raises(SummarizeError, match="non-empty model_label"):
        summarize_receipts_dir(d_model, [key], strict=True)

    # --strict gate 3: standalone receipts (run_id=None).
    d_run = _write_full_dir("strict_run", all_receipt_overrides={"run_id": None}, write_cert=False)
    with pytest.raises(SummarizeError, match="one non-null run_id"):
        summarize_receipts_dir(d_run, [key], strict=True)

    # --strict gate 4: FAKE_DEV_VERIFIER_DIGEST.
    d_fake = _write_full_dir(
        "strict_fake",
        all_receipt_overrides={"verifier_digest": FAKE_DEV_VERIFIER_DIGEST},
        write_cert=False,
    )
    with pytest.raises(SummarizeError, match="non-production verifier_digest"):
        summarize_receipts_dir(d_fake, [key], strict=True)

    # --strict gate 5: incomplete public split.
    d_inc = _write_full_dir("strict_incomplete", count=4, write_cert=False)
    with pytest.raises(SummarizeError, match=r"requires all 120 public receipts of 1\.1\.0"):
        summarize_receipts_dir(d_inc, [key], strict=True)

    # --strict gate 6: missing Run Certificate.
    d_nocert = _write_full_dir("strict_nocert", write_cert=False)
    with pytest.raises(SummarizeError, match="requires a signed Run Certificate"):
        summarize_receipts_dir(d_nocert, [key], strict=True)

    # --strict gate 7: single_attempt_policy=False.
    d_multi = _write_full_dir("strict_multi", cert_overrides={"single_attempt_policy": False})
    with pytest.raises(SummarizeError, match="single_attempt_policy=true"):
        summarize_receipts_dir(d_multi, [key], strict=True)

    # --strict gate 8: certification_class='self_reported'.
    d_self = _write_full_dir("strict_self", cert_overrides={"certification_class": "self_reported"})
    with pytest.raises(SummarizeError, match="certification_class='official'"):
        summarize_receipts_dir(d_self, [key], strict=True)

    # Cert-vs-receipt verifier_digest mismatch.
    d_cdig = _write_full_dir(
        "cert_digest_mismatch",
        count=4,
        cert_overrides={"certification_class": "self_reported", "verifier_digest": _DIGEST_B},
    )
    with pytest.raises(SummarizeError, match="verifier_digest disagrees"):
        summarize_receipts_dir(d_cdig, [key], strict=False)

    # Cert-vs-receipt receipt_digests hash mismatch (swap one local receipt after cert issued).
    d_rhash = _write_full_dir(
        "cert_rhash_mismatch", count=4, cert_overrides={"certification_class": "self_reported"}
    )
    altered = _receipt_payload(
        task_id="block-00-area",
        block_id="block-00",
        objective="area",
        score_ticks=990,
        score=0.99,
        points=99.0,
    )
    (d_rhash / "block-00-area.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", altered)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match="receipt_digests do not match"):
        summarize_receipts_dir(d_rhash, [key], strict=False)
