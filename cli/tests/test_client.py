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
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from frontierchip import __version__
from frontierchip.api import ApiError, HostedGradingClient
from frontierchip.artifacts import ArtifactDiscoveryError, discover_submissions, inspect_tar_archive
from frontierchip.cli import build_parser, main
from frontierchip.contract import (
    PUBLIC_TASK_COUNTS,
    RECEIPT_VERSION,
    RUN_CERTIFICATE_VERSION,
)
from frontierchip.crypto import (
    PINNED_VERIFYING_KEYS,
    ReceiptVerificationError,
    VerifyingKeyEntry,
    canonical_json_bytes,
    decode_strict_b64,
    load_verifying_keys,
    sha256_prefixed,
    signing_input_bytes,
    strict_json_loads,
    verify_receipt_file,
    verify_signed_document,
)
from frontierchip.doctor import format_doctor_report, run_doctor
from frontierchip.summarize import format_summary_table, summarize_receipts_dir

_TEST_VERIFIER_DIGEST = "sha256:" + "a" * 64
_TEST_ARTIFACT_SHA256 = "sha256:" + "b" * 64


def _make_keypair(key_id: str = "fc-ed25519-test-1") -> tuple[Ed25519PrivateKey, VerifyingKeyEntry]:
    priv = Ed25519PrivateKey.generate()
    pub_raw = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    entry = VerifyingKeyEntry(
        key_id=key_id,
        public_key_b64=base64.b64encode(pub_raw).decode("ascii"),
        algorithm="Ed25519",
        status="active",
        created_at="2026-12-18T00:00:00Z",
    )
    return priv, entry


def _sign_document(
    priv: Ed25519PrivateKey,
    key_id: str,
    kind: str,
    payload: dict[str, Any],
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


def _sample_receipt_payload(
    *,
    task_id: str = "opencores-jpeg-encoder-edap",
    block_id: str = "opencores-jpeg-encoder",
    objective: str = "edap",
    artifact_sha256: str = _TEST_ARTIFACT_SHA256,
    artifact_bytes: int = 1234,
    clock_period_ps: int | None = 5000,
    run_id: str | None = None,
    passed: bool = True,
    score_ticks: int = 750,
) -> dict[str, Any]:
    return {
        "receipt_version": RECEIPT_VERSION,
        "receipt_id": "rcpt_0123456789abcdef0123456789abcdef",
        "submission_id": "sub_0123456789abcdef0123456789abcdef",
        "run_id": run_id,
        "attempt_id": "att_1",
        "org_id": "org_test",
        "model_label": "test-model",
        "task_id": task_id,
        "block_id": block_id,
        "objective": objective,
        "split": "public",
        "artifact_sha256": artifact_sha256,
        "artifact_bytes": artifact_bytes,
        "clock_period_ps": clock_period_ps,
        "dedup_hit": False,
        "passed": passed,
        "failed_gate": None if passed else "timing",
        "score_ticks": score_ticks if passed else 0,
        "score": (score_ticks / 1000.0) if passed else 0.0,
        "points": (score_ticks / 10.0) if passed else 0.0,
        "metrics": (
            {"die_area_um2": 10000.0, "fmax_mhz": 200.0, "power_mw": 12.5} if passed else None
        ),
        "verifier_digest": _TEST_VERIFIER_DIGEST,
        "release_version": "1.2.0",
        "issued_at": "2026-12-18T10:00:00Z",
    }


def test_version_and_pinned_production_key() -> None:
    assert __version__ == "1.2.0"
    assert len(PINNED_VERIFYING_KEYS) == 1
    pinned = PINNED_VERIFYING_KEYS[0]
    assert pinned.key_id == "fc-ed25519-prod-2026-12"
    assert pinned.public_key_b64 == "p6wsdLCSN7T/zWuGLZ2sSF+MCu8OFIcNq1CqYXWIVZE="
    assert pinned.status == "active"
    raw = decode_strict_b64(pinned.public_key_b64, expected_bytes=32, label="pinned")
    pub = Ed25519PublicKey.from_public_bytes(raw)
    assert isinstance(pub, Ed25519PublicKey)


def test_ed25519_receipt_roundtrip_and_tamper_rejection(tmp_path: Path) -> None:
    priv, key_entry = _make_keypair()
    payload = _sample_receipt_payload()
    doc = _sign_document(priv, key_entry.key_id, "receipt", payload)

    verified = verify_signed_document(doc, [key_entry], expected_kind="receipt", pinned=True)
    assert verified.kind == "receipt"
    assert verified.key_id == key_entry.key_id
    assert verified.pinned is True
    assert verified.warning is None
    assert verified.payload["score_ticks"] == 750

    tampered = json.loads(json.dumps(doc))
    tampered["payload"]["score_ticks"] = 999
    tampered["payload"]["score"] = 0.999
    tampered["payload"]["points"] = 99.9
    with pytest.raises(ReceiptVerificationError, match="Ed25519 signature verification failed"):
        verify_signed_document(tampered, [key_entry])

    wrong_domain = _sign_document(priv, key_entry.key_id, "run_certificate", payload)
    with pytest.raises(ReceiptVerificationError, match="Ed25519 signature verification failed"):
        verify_signed_document(wrong_domain, [key_entry])

    revoked = VerifyingKeyEntry(
        key_id=key_entry.key_id,
        public_key_b64=key_entry.public_key_b64,
        status="revoked",
        revoked_at="2026-12-18T09:00:00Z",
    )
    with pytest.raises(ReceiptVerificationError, match="revoked"):
        verify_signed_document(doc, [revoked])

    receipt_file = tmp_path / "receipt.json"
    receipt_file.write_text(json.dumps(doc), encoding="utf-8")
    keyring_file = tmp_path / "meta.json"
    keyring_file.write_text(
        json.dumps(
            {
                "verifying_keys": [
                    {
                        "key_id": key_entry.key_id,
                        "public_key_b64": key_entry.public_key_b64,
                        "algorithm": "Ed25519",
                        "status": "active",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    keys, source, is_pinned = load_verifying_keys(keyring_file)
    assert is_pinned is False
    assert source.startswith("file:")
    res = verify_receipt_file(receipt_file, keys, expected_kind="receipt")
    assert res.payload["task_id"] == "opencores-jpeg-encoder-edap"


def test_strict_json_rejects_duplicates_and_nonfinite() -> None:
    with pytest.raises(ReceiptVerificationError, match="duplicate JSON key"):
        strict_json_loads('{"a": 1, "a": 2}')
    with pytest.raises(ReceiptVerificationError, match="non-finite"):
        strict_json_loads('{"x": NaN}')
    assert canonical_json_bytes({"b": -0.0, "a": 1}) == b'{"a":1,"b":0.0}'


def test_run_certificate_and_summarize_roundtrip(tmp_path: Path) -> None:
    priv, key_entry = _make_keypair()
    run_id = "run_0123456789abcdef0123456789abcdef"
    payload = _sample_receipt_payload(run_id=run_id, passed=True, score_ticks=800)
    receipt_doc = _sign_document(priv, key_entry.key_id, "receipt", payload)
    receipt_sha = sha256_prefixed(canonical_json_bytes(payload))

    (tmp_path / "opencores-jpeg-encoder-edap.receipt.json").write_text(
        json.dumps(receipt_doc), encoding="utf-8"
    )

    cert_payload = {
        "certificate_version": RUN_CERTIFICATE_VERSION,
        "certificate_id": "cert_0123456789abcdef0123456789abcdef",
        "run_id": run_id,
        "org_id": "org_test",
        "org_tier": "community",
        "certification_class": "self_reported",
        "model_label": "test-model",
        "split": "public",
        "single_attempt_policy": True,
        "run_created_at": "2026-12-18T09:50:00Z",
        "dedup_hit_count": 0,
        "prior_org_submissions_on_run_tasks": 0,
        "org_run_count": 1,
        "total_attempts": 1,
        "max_attempts_per_task": 1,
        "roster_sha256": sha256_prefixed(b"opencores-jpeg-encoder-edap"),
        "operator_voided_count": 0,
        "task_count": 1,
        "passed_count": 1,
        "mean_score": 0.8,
        "mean_points": 80.0,
        "public_30_mean_score": 0.8,
        "public_30_mean_points": 80.0,
        "per_objective": {
            "edap": {
                "task_count": 1,
                "passed_count": 1,
                "mean_score": 0.8,
                "mean_points": 80.0,
            }
        },
        "receipt_digests": [
            {
                "task_id": "opencores-jpeg-encoder-edap",
                "receipt_sha256": receipt_sha,
                "passed": True,
                "score_ticks": 800,
                "score": 0.8,
            }
        ],
        "private_15_summary": None,
        "verifier_digest": _TEST_VERIFIER_DIGEST,
        "release_version": "1.2.0",
        "issued_at": "2026-12-18T10:05:00Z",
    }
    cert_doc = _sign_document(priv, key_entry.key_id, "run_certificate", cert_payload)
    (tmp_path / "run_certificate.json").write_text(json.dumps(cert_doc), encoding="utf-8")

    summary = summarize_receipts_dir(tmp_path, [key_entry], trust_source="test", pinned=True)
    assert summary["mode"] == "certified_self_reported"
    assert summary["verified_receipt_count"] == 1
    assert summary["public"]["passed_count"] == 1
    table = format_summary_table(summary)
    assert f"PARTIAL (1/{PUBLIC_TASK_COUNTS['1.2.0']})" in table


def test_tar_inspection_and_artifact_discovery(tmp_path: Path) -> None:
    archive = tmp_path / "checkpoint.tar.gz"
    with (
        archive.open("wb") as raw_out,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, data in (("routed.odb", b"ODB-DATA"), ("period_ps", b"5000\n")):
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    is_archive, period = inspect_tar_archive(archive)
    assert is_archive is True
    assert period == 5000

    bad_archive = tmp_path / "bad.tar.gz"
    with (
        bad_archive.open("wb") as raw_out,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, data in (("routed.odb", b"ODB"), ("evil.txt", b"nope")):
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    with pytest.raises(ArtifactDiscoveryError, match="disallowed archive member"):
        inspect_tar_archive(bad_archive)

    odb = tmp_path / "routed.odb"
    odb.write_bytes(b"RAW-ODB")
    cands = discover_submissions(odb, task_id="basilisk-digital-area")
    assert len(cands) == 1
    assert cands[0].clock_period_ps is None

    with pytest.raises(ArtifactDiscoveryError, match="fixed-period objective"):
        discover_submissions(odb, task_id="basilisk-digital-area", clock_period_ps=5000)
    with pytest.raises(ArtifactDiscoveryError, match="variable-frequency objective"):
        discover_submissions(odb, task_id="basilisk-digital-edap")


def test_cli_parser_and_mocked_submit_end_to_end(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parser = build_parser()
    assert parser.prog == "frontierchip"
    assert parser.description == "FrontierChip API."
    help_text = parser.format_help()
    assert "{submit,status,run,doctor}" in help_text
    for removed in ("auth", "verify-receipt", "summarize"):
        with pytest.raises(SystemExit):
            parser.parse_args([removed])
    for removed_flag in (
        "--allow-insecure-http",
        "--dev-allow-unpinned-meta",
        "--pubkey",
        "--split",
        "--create-run",
        "--new-run",
        "--multi-attempt",
        "--attempt-id",
        "--infra-retries",
        "--poll-interval",
        "--harbor-reward-dir",
        "--force",
        "--certify",
        "--model-label",
    ):
        with pytest.raises(SystemExit):
            parser.parse_args(["submit", "job-dir", removed_flag])

    priv, key_entry = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key_entry,))

    odb = tmp_path / "routed.odb"
    odb_bytes = b"MOCK-ROUTED-ODB-PAYLOAD"
    odb.write_bytes(odb_bytes)
    artifact_sha = "sha256:" + hashlib.sha256(odb_bytes).hexdigest()

    payload = _sample_receipt_payload(
        task_id="basilisk-digital-area",
        block_id="basilisk-digital",
        objective="area",
        artifact_sha256=artifact_sha,
        artifact_bytes=len(odb_bytes),
        clock_period_ps=None,
        score_ticks=625,
    )
    signed_receipt = _sign_document(priv, key_entry.key_id, "receipt", payload)
    seen_user_agents: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        ua = request.headers.get("user-agent", "")
        if request.url.path.startswith("/v1/"):
            seen_user_agents.append(ua)
        if request.method == "GET" and request.url.path == "/v1/meta":
            return httpx.Response(
                200,
                json={"certified_verifier_digest": _TEST_VERIFIER_DIGEST},
            )
        if request.method == "GET" and request.url.path == "/v1/auth/whoami":
            return httpx.Response(
                200,
                json={
                    "org_id": "org_test",
                    "key_id": "k_1",
                    "tier": "community",
                    "allow_private_15": False,
                    "limits": {"requests_per_hour": 100, "concurrent_jobs": 4},
                    "usage": {"window_requests_remaining": 99, "active_jobs": 0},
                    "release_version": "1.0.0",
                    "certified_verifier_digest": _TEST_VERIFIER_DIGEST,
                },
            )
        if request.method == "POST" and request.url.path == "/v1/submissions/init":
            return httpx.Response(
                200,
                json={
                    "submission_id": payload["submission_id"],
                    "upload": {"method": "PUT", "url": "/upload/mock-object"},
                },
            )
        if request.method == "PUT" and request.url.path == "/upload/mock-object":
            assert request.read() == odb_bytes
            return httpx.Response(200)
        if (
            request.method == "POST"
            and request.url.path == f"/v1/submissions/{payload['submission_id']}/finalize"
        ):
            return httpx.Response(
                200,
                json={"submission_id": payload["submission_id"], "status": "queued"},
            )
        if (
            request.method == "GET"
            and request.url.path == f"/v1/submissions/{payload['submission_id']}"
        ):
            return httpx.Response(
                200,
                json={
                    "submission_id": payload["submission_id"],
                    "task_id": payload["task_id"],
                    "status": "completed",
                    "passed": True,
                    "failed_gate": None,
                    "score_ticks": 625,
                    "score": 0.625,
                    "points": 62.5,
                    "metrics": payload["metrics"],
                    "verifier_digest": _TEST_VERIFIER_DIGEST,
                    "receipt": signed_receipt,
                },
            )
        if request.method == "POST" and request.url.path == "/v1/runs":
            return httpx.Response(
                200,
                json={
                    "run_id": "run_0123456789abcdef0123456789abcdef",
                    "model_label": "test-model",
                    "split": "public",
                    "single_attempt_policy": True,
                    "expected_task_count": 120,
                    "created_at": "2026-12-18T10:00:00Z",
                },
            )
        if (
            request.method == "GET"
            and request.url.path == "/v1/runs/run_0123456789abcdef0123456789abcdef"
        ):
            return httpx.Response(
                200,
                json={
                    "run_id": "run_0123456789abcdef0123456789abcdef",
                    "model_label": "test-model",
                    "split": "public",
                    "status": "open",
                    "completed_count": 1,
                    "expected_task_count": 120,
                    "passed_count": 1,
                },
            )
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)
    out_dir = tmp_path / "receipts"

    rc = main(
        [
            "submit",
            str(odb),
            "--release",
            "1.2.0",
            "--task",
            "basilisk-digital-area",
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test_key",
            "--out-dir",
            str(out_dir),
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc == 0
    captured = json.loads(capsys.readouterr().out)
    assert captured["submitted_count"] == 1
    assert captured["error_count"] == 0
    assert (out_dir / "basilisk-digital-area.receipt.json").is_file()
    assert any(ua == f"frontierchip/{__version__}" for ua in seen_user_agents)

    rc_status = main(
        [
            "status",
            payload["submission_id"],
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test_key",
            "--json",
        ],
        transport=transport,
    )
    assert rc_status == 0
    assert json.loads(capsys.readouterr().out)["status"] == "completed"

    rc_run_create = main(
        [
            "run",
            "create",
            "--model-label",
            "test-model",
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test_key",
            "--json",
        ],
        transport=transport,
    )
    assert rc_run_create == 0
    run_id = json.loads(capsys.readouterr().out)["run_id"]
    assert run_id == "run_0123456789abcdef0123456789abcdef"

    rc_run_show = main(
        [
            "run",
            "show",
            run_id,
            "--api-url",
            "http://testserver",
            "--api-key",
            "fc_test_key",
            "--json",
        ],
        transport=transport,
    )
    assert rc_run_show == 0
    assert json.loads(capsys.readouterr().out)["completed_count"] == 1

    with HostedGradingClient(base_url="http://testserver", transport=transport) as client:
        assert client._api_client.headers["user-agent"] == f"frontierchip/{__version__}"


def test_insecure_http_error_has_no_stale_flag() -> None:
    with pytest.raises(ApiError, match="https:// is required") as exc_info:
        HostedGradingClient(base_url="http://api.example.com")
    assert "--allow-insecure-http" not in str(exc_info.value)


def test_doctor_checks_and_cli(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pinned = PINNED_VERIFYING_KEYS[0]
    secret_key = "fc_live_super_secret_do_not_leak"

    repo_root = tmp_path / "repo"
    task_dir = repo_root / "pd" / "tasks" / "demo-task"
    (task_dir / "environment").mkdir(parents=True)
    (repo_root / "pd" / "index.json").write_text("{}", encoding="utf-8")
    blob_data = b"blob-payload"
    (task_dir / "environment" / "a.bin").write_bytes(blob_data)
    (task_dir / "blobs.json").write_text(
        json.dumps({"files": [{"path": "environment/a.bin", "size": len(blob_data)}]}),
        encoding="utf-8",
    )

    def ok_runner(argv: list[str], _timeout: float) -> tuple[int, str]:
        if argv[:2] == ["docker", "info"]:
            return 0, "27.5.1"
        if argv[:3] == ["docker", "compose", "version"]:
            return 0, "2.32.4"
        if argv[:3] == ["docker", "buildx", "version"]:
            return 0, "github.com/docker/buildx v0.20.1"
        if argv[:2] == ["harbor", "--version"]:
            return 0, "harbor 0.28.3"
        raise AssertionError(f"unexpected cmd: {argv}")

    def api_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/health":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/v1/meta":
            return httpx.Response(
                200,
                json={
                    "benchmark_release": "1.2.0",
                    "verifying_keys": [
                        {
                            "key_id": pinned.key_id,
                            "public_key_b64": pinned.public_key_b64,
                            "algorithm": "Ed25519",
                            "status": "active",
                        }
                    ],
                },
            )
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(
                200,
                json={
                    "org_id": "org_demo",
                    "tier": "community",
                    "limits": {"requests_per_hour": 100},
                    "usage": {"window_requests_remaining": 95},
                },
            )
        raise AssertionError(f"unexpected url: {request.url}")

    transport = httpx.MockTransport(api_handler)
    report = run_doctor(
        task_id="demo-task",
        api_url="http://testserver",
        api_key=secret_key,
        cwd=repo_root,
        system_name="Linux",
        machine="x86_64",
        run_cmd=ok_runner,
        transport=transport,
    )
    assert report["ok"] is True
    by_name = {c["name"]: c for c in report["checks"]}
    assert by_name["platform"]["status"] == "pass"
    assert by_name["docker"]["status"] == "pass"
    assert by_name["docker_compose"]["status"] == "pass"
    assert by_name["docker_buildx"]["status"] == "pass"
    assert by_name["harbor"]["status"] == "pass"
    assert by_name["api"]["status"] == "pass"
    assert by_name["auth"]["status"] == "pass"
    assert by_name["blobs"]["status"] == "pass"
    rendered = format_doctor_report(report)
    assert secret_key not in rendered
    assert secret_key not in json.dumps(report)

    def warn_fail_runner(argv: list[str], _timeout: float) -> tuple[int, str]:
        if argv[:2] == ["docker", "info"]:
            return 1, "cannot connect"
        if argv[:3] == ["docker", "compose", "version"]:
            return 0, "2.24.0"
        if argv[:3] == ["docker", "buildx", "version"]:
            return 1, ""
        if argv[:2] == ["harbor", "--version"]:
            return 127, ""
        raise AssertionError(f"unexpected cmd: {argv}")

    monkeypatch.delenv("FC_API_KEY", raising=False)
    bad = run_doctor(
        task_id="missing-task",
        api_url="http://testserver",
        api_key=None,
        cwd=repo_root,
        system_name="Darwin",
        machine="arm64",
        run_cmd=warn_fail_runner,
        transport=transport,
    )
    assert bad["ok"] is False
    bad_map = {c["name"]: c for c in bad["checks"]}
    assert bad_map["platform"]["status"] == "warn"
    assert bad_map["docker"]["status"] == "fail"
    assert bad_map["docker_compose"]["status"] == "warn"
    assert bad_map["docker_buildx"]["status"] == "warn"
    assert bad_map["harbor"]["status"] == "fail"
    assert bad_map["auth"]["status"] == "warn"
    assert bad_map["blobs"]["status"] == "fail"

    monkeypatch.setattr("frontierchip.doctor._default_run_cmd", ok_runner)
    monkeypatch.chdir(repo_root)
    rc = main(
        ["doctor", "--task", "demo-task", "--api-url", "http://testserver", "--json"],
        transport=transport,
    )
    assert rc == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["ok"] is True
