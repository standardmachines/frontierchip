"""Mutation-resistant negative security tests for frontierchip.crypto."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from frontierchip.contract import (
    FAKE_DEV_VERIFIER_DIGEST,
    OBJECTIVES,
    PUBLIC_TASK_COUNTS,
    RECEIPT_VERSION,
    RUN_CERTIFICATE_VERSION,
)
from frontierchip.crypto import (
    ReceiptVerificationError,
    VerifyingKeyEntry,
    decode_strict_b64,
    load_verifying_keys,
    parse_verifying_keys_json,
    sha256_prefixed,
    signing_input_bytes,
    strict_json_loads,
    verify_receipt_file,
    verify_signed_document,
    verify_submission_receipt,
)

_VERIFIER_DIGEST = "sha256:" + "a" * 64
_ARTIFACT_SHA256 = "sha256:" + "b" * 64
_RUN_ID = "run_0123456789abcdef0123456789abcdef"


def _make_keypair(
    key_id: str = "fc-ed25519-sec-1",
    *,
    status: str = "active",
    expires_at: str | None = None,
    revoked_at: str | None = None,
) -> tuple[Ed25519PrivateKey, VerifyingKeyEntry]:
    priv = Ed25519PrivateKey.generate()
    pub_raw = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    entry = VerifyingKeyEntry(
        key_id=key_id,
        public_key_b64=base64.b64encode(pub_raw).decode("ascii"),
        algorithm="Ed25519",
        status=status,
        created_at="2026-12-01T00:00:00Z",
        expires_at=expires_at,
        revoked_at=revoked_at,
    )
    return priv, entry


def _sign(
    priv: Ed25519PrivateKey,
    key_id: str,
    kind: str,
    payload: dict[str, Any],
    *,
    algorithm: str = "Ed25519",
) -> dict[str, Any]:
    sig = priv.sign(signing_input_bytes(kind, payload))
    return {
        "payload": payload,
        "signature": {
            "algorithm": algorithm,
            "key_id": key_id,
            "signature_b64": base64.b64encode(sig).decode("ascii"),
        },
    }


def _receipt_payload(**overrides: Any) -> dict[str, Any]:
    passed = overrides.get("passed", True)
    score_ticks = overrides.get("score_ticks", 750 if passed else 0)
    base: dict[str, Any] = {
        "receipt_version": RECEIPT_VERSION,
        "receipt_id": "rcpt_0123456789abcdef0123456789abcdef",
        "submission_id": "sub_0123456789abcdef0123456789abcdef",
        "run_id": _RUN_ID,
        "attempt_id": "att_1",
        "org_id": "org_sec",
        "model_label": "sec-model",
        "task_id": "opencores-jpeg-encoder-edap",
        "block_id": "opencores-jpeg-encoder",
        "objective": "edap",
        "split": "public",
        "artifact_sha256": _ARTIFACT_SHA256,
        "artifact_bytes": 4096,
        "clock_period_ps": 1200,
        "dedup_hit": False,
        "passed": passed,
        "failed_gate": None if passed else "timing",
        "score_ticks": score_ticks,
        "score": score_ticks / 1000.0,
        "points": score_ticks / 10.0,
        "metrics": (
            {"die_area_um2": 10000.0, "fmax_mhz": 500.0, "power_mw": 10.0} if passed else None
        ),
        "verifier_digest": _VERIFIER_DIGEST,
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


def _public_cert_payload(
    *,
    task_count: int = 1,
    certification_class: str = "self_reported",
    **overrides: Any,
) -> dict[str, Any]:
    receipt_digests: list[dict[str, Any]] = []
    per_obj_counts: dict[str, list[int]] = {obj: [0, 0, 0] for obj in OBJECTIVES}
    for idx in range(task_count):
        obj = OBJECTIVES[idx % len(OBJECTIVES)]
        block = f"block-{idx // len(OBJECTIVES):02d}"
        tid = f"{block}-{obj}"
        receipt_digests.append(
            {
                "task_id": tid,
                "receipt_sha256": sha256_prefixed(f"rcpt-{tid}".encode()),
                "passed": True,
                "score_ticks": 800,
                "score": 0.8,
            }
        )
        per_obj_counts[obj][0] += 1
        per_obj_counts[obj][1] += 1
        per_obj_counts[obj][2] += 800

    per_objective = {
        obj: {
            "task_count": c[0],
            "passed_count": c[1],
            "mean_score": round(c[2] / (1000.0 * c[0]), 6),
            "mean_points": round(c[2] / (10.0 * c[0]), 2),
        }
        for obj, c in per_obj_counts.items()
        if c[0] > 0
    }
    roster_sha = sha256_prefixed(
        "\n".join(sorted(entry["task_id"] for entry in receipt_digests)).encode("utf-8")
    )
    base: dict[str, Any] = {
        "certificate_version": RUN_CERTIFICATE_VERSION,
        "certificate_id": "cert_0123456789abcdef0123456789abcdef",
        "run_id": _RUN_ID,
        "org_id": "org_sec",
        "org_tier": "official-eval" if certification_class == "official" else "community",
        "certification_class": certification_class,
        "model_label": "sec-model",
        "split": "public",
        "single_attempt_policy": True,
        "run_created_at": "2026-12-18T09:00:00Z",
        "dedup_hit_count": 0,
        "prior_org_submissions_on_run_tasks": 0,
        "org_run_count": 1,
        "total_attempts": task_count,
        "max_attempts_per_task": 1,
        "roster_sha256": roster_sha,
        "operator_voided_count": 0,
        "task_count": task_count,
        "passed_count": task_count,
        "mean_score": 0.8,
        "mean_points": 80.0,
        "public_30_mean_score": 0.8,
        "public_30_mean_points": 80.0,
        "per_objective": per_objective,
        "receipt_digests": receipt_digests,
        "private_15_summary": None,
        "verifier_digest": _VERIFIER_DIGEST,
        "release_version": "1.1.0",
        "benchmark_release": "1.1.0",
        "task_corpus_version": "pd-tasks/1.1.0",
        "judge_version": "judge/1.1.0",
        "compat_profile": "strict",
        "legacy_compat_flags_active": [],
        "issued_at": "2026-12-18T10:05:00Z",
    }
    base.update(overrides)
    return base


def test_expired_keys_rejected_at_and_after_expiry() -> None:
    priv, active_key = _make_keypair(expires_at="2026-12-18T10:00:01Z")
    payload = _receipt_payload(issued_at="2026-12-18T10:00:00Z")
    doc = _sign(priv, active_key.key_id, "receipt", payload)
    # Control: valid 1s before expiry.
    verify_signed_document(doc, [active_key], expected_kind="receipt")

    at_expiry = VerifyingKeyEntry(
        key_id=active_key.key_id,
        public_key_b64=active_key.public_key_b64,
        expires_at="2026-12-18T10:00:00Z",
    )
    with pytest.raises(ReceiptVerificationError, match="expired"):
        verify_signed_document(doc, [at_expiry], expected_kind="receipt")

    past_expiry = VerifyingKeyEntry(
        key_id=active_key.key_id,
        public_key_b64=active_key.public_key_b64,
        expires_at="2026-12-18T09:59:59Z",
    )
    with pytest.raises(ReceiptVerificationError, match="expired"):
        verify_signed_document(doc, [past_expiry], expected_kind="receipt")


def test_non_ed25519_algorithm_and_extra_envelope_keys_rejected(tmp_path: Path) -> None:
    priv, key = _make_keypair()
    payload = _receipt_payload()

    bad_algo_doc = _sign(priv, key.key_id, "receipt", payload, algorithm="RSA-PSS")
    with pytest.raises(ReceiptVerificationError, match="unsupported signature algorithm"):
        verify_signed_document(bad_algo_doc, [key])

    with pytest.raises(ReceiptVerificationError, match="unsupported key algorithm"):
        parse_verifying_keys_json(
            [{"key_id": "k1", "public_key_b64": key.public_key_b64, "algorithm": "ECDSA"}]
        )

    rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rsa_pem = rsa_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    pem_path = tmp_path / "rsa.pem"
    pem_path.write_bytes(rsa_pem)
    with pytest.raises(ReceiptVerificationError, match="not an Ed25519 public key"):
        load_verifying_keys(pem_path)

    valid_doc = _sign(priv, key.key_id, "receipt", payload)
    extra_key_doc = {**valid_doc, "extra": True}
    with pytest.raises(ReceiptVerificationError, match="exactly 'payload' and 'signature'"):
        verify_signed_document(extra_key_doc, [key])

    ambiguous = _sign(
        priv,
        key.key_id,
        "receipt",
        {**payload, "certificate_version": RUN_CERTIFICATE_VERSION},
    )
    with pytest.raises(ReceiptVerificationError, match="ambiguous document"):
        verify_signed_document(ambiguous, [key])

    with pytest.raises(ReceiptVerificationError, match="expected run_certificate, got receipt"):
        verify_signed_document(valid_doc, [key], expected_kind="run_certificate")


def test_non_canonical_base64_rejected() -> None:
    raw = bytes(range(32))
    canonical = base64.b64encode(raw).decode("ascii")
    assert decode_strict_b64(canonical, expected_bytes=32, label="test") == raw

    # Flip unused low bits in final base64 sextet before '=' padding.
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    last_char = canonical[-2]
    mutated_char = alphabet[(alphabet.index(last_char) ^ 1)]
    non_canonical = canonical[:-2] + mutated_char + "="
    assert base64.b64decode(non_canonical, validate=True) == raw
    with pytest.raises(ReceiptVerificationError, match="not canonically base64-encoded"):
        decode_strict_b64(non_canonical, expected_bytes=32, label="test")

    with pytest.raises(ReceiptVerificationError, match="decoded to 31 bytes"):
        decode_strict_b64(base64.b64encode(raw[:-1]).decode("ascii"), expected_bytes=32, label="t")

    with pytest.raises(ReceiptVerificationError, match="not valid standard base64"):
        decode_strict_b64(
            canonical.replace("+", "-").replace("/", "_") + "!", expected_bytes=32, label="t"
        )


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"benchmark_release": "   "}, "invalid benchmark_release"),
        ({"task_corpus_version": "pd-tasks/9.9.9"}, "invalid task_corpus_version"),
        ({"judge_version": "not-judge/1.0"}, "invalid judge_version"),
        ({"compat_profile": "lenient"}, "invalid compat_profile"),
        ({"legacy_compat_flags_active": ["unknown_flag"]}, "invalid legacy_compat_flags_active"),
        (
            {
                "compat_profile": "strict",
                "legacy_compat_flags_active": ["legacy_v1_run_global_connect"],
            },
            "legacy_compat_flags_active",
        ),
        (
            {
                "benchmark_release": "1.1.0",
                "compat_profile": None,
                "legacy_compat_flags_active": ["allow_legacy_missing_welltaps"],
            },
            "legacy_compat_flags_active",
        ),
        (
            {
                "benchmark_release": "1.1.0",
                "compat_profile": "v1.0-compat",
                "task_corpus_version": "pd-tasks/1.0.0",
            },
            "v1.0-compat",
        ),
        (
            {
                "benchmark_release": "1.0.0-regraded",
                "release_version": "1.0.0-regraded",
                "compat_profile": "v1.0-compat",
                "task_corpus_version": "pd-tasks/1.1.0",
            },
            "requires task_corpus_version='pd-tasks/1.0.0'",
        ),
        (
            {
                "benchmark_release": "1.1.0",
                "compat_profile": "strict",
                "task_corpus_version": "pd-tasks/1.0.0",
            },
            "requires task_corpus_version='pd-tasks/1.1.0'",
        ),
        (
            {
                "benchmark_release": "1.1.1",
                "release_version": "1.1.1",
                "compat_profile": "strict",
                "task_corpus_version": "pd-tasks/1.0.0",
            },
            "requires task_corpus_version in",
        ),
        (
            {
                "benchmark_release": "1.2.0",
                "release_version": "1.2.0",
                "compat_profile": "strict",
                "task_corpus_version": "pd-tasks/1.1.1",
            },
            "requires task_corpus_version='pd-tasks/1.2.0'",
        ),
        (
            {
                "benchmark_release": "1.2.1",
                "release_version": "1.2.1",
                "compat_profile": "strict",
                "task_corpus_version": "pd-tasks/1.2.0",
            },
            "requires task_corpus_version='pd-tasks/1.2.1'",
        ),
        (
            {
                "benchmark_release": "1.2.0",
                "release_version": "1.2.0",
                "legacy_compat_flags_active": ["allow_legacy_missing_welltaps"],
            },
            "legacy_compat_flags_active",
        ),
    ],
)
def test_versioning_invariants_rejected(overrides: dict[str, Any], match: str) -> None:
    priv, key = _make_keypair()
    payload = _receipt_payload(**overrides)
    doc = _sign(priv, key.key_id, "receipt", payload)
    with pytest.raises(ReceiptVerificationError, match=match):
        verify_signed_document(doc, [key], expected_kind="receipt")


@pytest.mark.parametrize("release", ["1.1.1", "1.2.0", "1.2.1", "1.2.99"])
def test_receipt_accepted_with_its_own_corpus(release: str) -> None:
    priv, key = _make_keypair()
    payload = _receipt_payload(
        release_version=release,
        benchmark_release=release,
        task_corpus_version=f"pd-tasks/{release}",
        judge_version=f"judge/{release}",
        compat_profile="strict",
    )
    doc = _sign(priv, key.key_id, "receipt", payload)
    verified = verify_signed_document(doc, [key], expected_kind="receipt")
    assert verified.payload["benchmark_release"] == release
    assert verified.payload["task_corpus_version"] == f"pd-tasks/{release}"


def test_official_cert_rejects_legacy_compat_flags() -> None:
    priv, key = _make_keypair()
    payload = _public_cert_payload(
        task_count=PUBLIC_TASK_COUNTS["1.1"],
        certification_class="official",
        benchmark_release="1.0.0-regraded",
        release_version="1.0.0-regraded",
        task_corpus_version="pd-tasks/1.0.0",
        compat_profile="v1.0-compat",
        legacy_compat_flags_active=["legacy_v1_run_global_connect"],
    )
    doc = _sign(priv, key.key_id, "run_certificate", payload)
    with pytest.raises(ReceiptVerificationError, match="legacy_compat_flags_active"):
        verify_signed_document(doc, [key], expected_kind="run_certificate")


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        (
            {
                "passed": False,
                "failed_gate": "timing",
                "score_ticks": 10,
                "score": 0.01,
                "points": 1.0,
                "metrics": None,
            },
            "failed receipt must have score_ticks == 0",
        ),
        (
            {
                "passed": False,
                "failed_gate": "infra_error",
                "score_ticks": 0,
                "score": 0.0,
                "points": 0.0,
                "metrics": None,
            },
            "invalid failed_gate",
        ),
        (
            {
                "passed": False,
                "failed_gate": "timing",
                "score_ticks": 0,
                "score": 0.0,
                "points": 0.0,
                "metrics": {"die_area_um2": 1.0, "fmax_mhz": 1.0},
            },
            "metrics == null",
        ),
        (
            {"passed": True, "score_ticks": 750, "score": 0.751, "points": 75.0},
            "inconsistent with score_ticks",
        ),
        (
            {"passed": True, "score_ticks": 750, "score": 0.75, "points": 75.5},
            "inconsistent with score_ticks",
        ),
        (
            {"passed": True, "score_ticks": 1001, "score": 1.0, "points": 100.0},
            "score_ticks must be an integer",
        ),
        ({"passed": True, "failed_gate": "timing"}, "failed_gate == null"),
        (
            {"passed": True, "metrics": {"die_area_um2": -1.0, "fmax_mhz": 100.0}},
            "invalid public metric die_area_um2",
        ),
        (
            {"passed": True, "metrics": {"die_area_um2": 100.0, "fmax_mhz": 0.0}},
            "invalid public metric fmax_mhz",
        ),
        (
            {
                "passed": True,
                "metrics": {"die_area_um2": 100.0, "fmax_mhz": 100.0, "power_mw": -0.1},
            },
            "invalid public metric power_mw",
        ),
        ({"artifact_bytes": 0}, "invalid artifact_bytes"),
        ({"clock_period_ps": 0}, "invalid clock_period_ps"),
        ({"artifact_sha256": "md5:deadbeef"}, "invalid artifact_sha256"),
        ({"verifier_digest": "sha256:short"}, "invalid verifier_digest"),
    ],
)
def test_receipt_payload_invariants_rejected(overrides: dict[str, Any], match: str) -> None:
    priv, key = _make_keypair()
    payload = _receipt_payload(**overrides)
    doc = _sign(priv, key.key_id, "receipt", payload)
    with pytest.raises(ReceiptVerificationError, match=match):
        verify_signed_document(doc, [key], expected_kind="receipt")


def test_run_certificate_invariants_rejected() -> None:
    priv, key = _make_keypair()

    # Control: valid official certificate passes.
    valid_official = _public_cert_payload(
        task_count=PUBLIC_TASK_COUNTS["1.1"], certification_class="official"
    )
    verify_signed_document(
        _sign(priv, key.key_id, "run_certificate", valid_official),
        [key],
        expected_kind="run_certificate",
    )

    # A cleared attempt leaves the run official. 1.1.1 certificates don't have this field.
    cleared = valid_official | {"cleared_public_attempts": 1}
    cleared |= {"total_attempts": cleared["total_attempts"] + 1, "max_attempts_per_task": 2}
    verify_signed_document(_sign(priv, key.key_id, "run_certificate", cleared), [key])
    for bad in (-1, True, None, "1"):
        document = _sign(
            priv, key.key_id, "run_certificate", cleared | {"cleared_public_attempts": bad}
        )
        with pytest.raises(ReceiptVerificationError, match="cleared_public_attempts"):
            verify_signed_document(document, [key])

    # FAKE_DEV_VERIFIER_DIGEST forbidden on official certificate.
    fake_official = _public_cert_payload(
        task_count=PUBLIC_TASK_COUNTS["1.1"],
        certification_class="official",
        verifier_digest=FAKE_DEV_VERIFIER_DIGEST,
    )
    with pytest.raises(ReceiptVerificationError, match="dev sentinel verifier_digest"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", fake_official), [key])

    # operator_voided_count != 0 forbidden on official certificate.
    voided_official = _public_cert_payload(
        task_count=PUBLIC_TASK_COUNTS["1.1"],
        certification_class="official",
        operator_voided_count=1,
    )
    with pytest.raises(ReceiptVerificationError, match="operator_voided_count == 0"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", voided_official), [key])

    # Official public certificate with fewer than 120 tasks rejected.
    short_official = _public_cert_payload(task_count=10, certification_class="official")
    with pytest.raises(ReceiptVerificationError, match="requires exactly 120 tasks"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", short_official), [key])

    # roster_sha256 tampering rejected.
    bad_roster = _public_cert_payload(task_count=4, roster_sha256="sha256:" + "0" * 64)
    with pytest.raises(ReceiptVerificationError, match="roster_sha256 disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_roster), [key])

    # mean_score tampering rejected.
    bad_mean = _public_cert_payload(task_count=4, mean_score=0.95, mean_points=95.0)
    with pytest.raises(ReceiptVerificationError, match="mean_score disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_mean), [key])

    # public_30_mean_score tampering rejected.
    bad_pub_mean = _public_cert_payload(
        task_count=4, public_30_mean_score=0.5, public_30_mean_points=50.0
    )
    with pytest.raises(ReceiptVerificationError, match="public_30_mean_score disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pub_mean), [key])

    # Failed entry with nonzero score_ticks in receipt_digests rejected.
    bad_entry = _public_cert_payload(task_count=1)
    bad_entry["receipt_digests"][0]["passed"] = False
    bad_entry["passed_count"] = 0
    with pytest.raises(ReceiptVerificationError, match="failed certificate receipt entry"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_entry), [key])


def test_verify_submission_receipt_binding_rejects_mismatches() -> None:
    priv, key = _make_keypair()
    payload = _receipt_payload()
    signed = _sign(priv, key.key_id, "receipt", payload)
    submission = {
        "submission_id": payload["submission_id"],
        "task_id": payload["task_id"],
        "status": "completed",
        "passed": payload["passed"],
        "failed_gate": payload["failed_gate"],
        "score_ticks": payload["score_ticks"],
        "score": payload["score"],
        "points": payload["points"],
        "metrics": payload["metrics"],
        "verifier_digest": payload["verifier_digest"],
        "receipt": signed,
    }
    # Control passes.
    verify_submission_receipt(
        submission,
        [key],
        expected_task_id=payload["task_id"],
        expected_artifact_sha256=payload["artifact_sha256"],
        expected_clock_period_ps=payload["clock_period_ps"],
        expected_run_id=payload["run_id"],
    )

    with pytest.raises(ReceiptVerificationError, match="artifact_sha256 disagrees"):
        verify_submission_receipt(submission, [key], expected_artifact_sha256="sha256:" + "f" * 64)
    with pytest.raises(ReceiptVerificationError, match="task_id disagrees"):
        verify_submission_receipt(submission, [key], expected_task_id="other-task-edap")
    with pytest.raises(ReceiptVerificationError, match="clock_period_ps disagrees"):
        verify_submission_receipt(submission, [key], expected_clock_period_ps=9999)
    with pytest.raises(ReceiptVerificationError, match="run_id disagrees"):
        verify_submission_receipt(submission, [key], expected_run_id="run_" + "f" * 32)

    for field, bad_val in (
        ("submission_id", "sub_" + "f" * 32),
        ("task_id", "spoofed-task"),
        ("passed", False),
        ("failed_gate", "timing"),
        ("score_ticks", 999),
        ("score", 0.999),
        ("points", 99.9),
        ("metrics", {"die_area_um2": 1.0, "fmax_mhz": 9999.0}),
        ("verifier_digest", "sha256:" + "e" * 64),
    ):
        spoofed = {**submission, field: bad_val}
        with pytest.raises(
            ReceiptVerificationError, match=f"unsigned submission field {field!r} disagrees"
        ):
            verify_submission_receipt(spoofed, [key])


def test_symlinks_and_http_pubkey_url_rejected(tmp_path: Path) -> None:
    priv, key = _make_keypair()
    doc = _sign(priv, key.key_id, "receipt", _receipt_payload())

    real_receipt = tmp_path / "real.receipt.json"
    real_receipt.write_text(json.dumps(doc), encoding="utf-8")
    link_receipt = tmp_path / "link.receipt.json"
    link_receipt.symlink_to(real_receipt)
    with pytest.raises(ReceiptVerificationError, match="symlinked receipt"):
        verify_receipt_file(link_receipt, [key])

    real_key = tmp_path / "real.pub"
    real_key.write_text(key.public_key_b64 + "\n", encoding="utf-8")
    link_key = tmp_path / "link.pub"
    link_key.symlink_to(real_key)
    with pytest.raises(ReceiptVerificationError, match="symlinked"):
        load_verifying_keys(link_key)

    with pytest.raises(ReceiptVerificationError, match="insecure http://"):
        load_verifying_keys("http://keys.example.com/v1/meta")

    with pytest.raises(ReceiptVerificationError, match="non-finite"):
        strict_json_loads('{"x": Infinity}')
    with pytest.raises(ReceiptVerificationError, match="non-finite"):
        strict_json_loads('{"x": -Infinity}')
