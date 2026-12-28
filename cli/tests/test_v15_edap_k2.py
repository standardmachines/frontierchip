"""Tests for FrontierChip v1.5 (EDAP-only, k=2, 30 public + 30 private = 120 episodes)."""

from __future__ import annotations

import base64
import hashlib
import json
import random
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from frontierchip.api import ApiError, HostedGradingClient
from frontierchip.cli import main
from frontierchip.contract import (
    PENDING_SUBMISSION_SCHEMA,
    PRIVATE_TASK_COUNTS,
    PUBLIC_TASK_COUNTS,
    RECEIPT_VERSION,
    RELEASE_API_URLS,
    RELEASE_ATTEMPTS_PER_TASK,
    RELEASE_OBJECTIVES,
    RUN_CERTIFICATE_VERSION,
    release_spec,
)
from frontierchip.crypto import (
    ReceiptVerificationError,
    VerifyingKeyEntry,
    canonical_json_bytes,
    sha256_prefixed,
    signing_input_bytes,
    verify_signed_document,
    verify_submission_receipt,
)
from frontierchip.summarize import SummarizeError, format_summary_table, summarize_receipts_dir

_VERIFIER_DIGEST = "sha256:" + "a" * 64
_ARTIFACT_SHA = "sha256:" + "b" * 64
_RUN_ID = "run_15151515151515151515151515151515"


def _make_keypair(key_id: str = "fc-ed25519-v15-1") -> tuple[Ed25519PrivateKey, VerifyingKeyEntry]:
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
        created_at="2026-12-27T00:00:00Z",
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


def _v15_receipt(
    *,
    block_id: str = "block-00",
    objective: str = "edap",
    split: str = "public",
    attempt_id: str = "att_0",
    passed: bool = True,
    score_ticks: int = 700,
    **overrides: Any,
) -> dict[str, Any]:
    task_id = f"{block_id}-{objective}"
    uid = hashlib.sha256(f"{split}:{task_id}:{attempt_id}".encode()).hexdigest()[:32]
    eff_ticks = score_ticks if passed else 0
    base: dict[str, Any] = {
        "receipt_version": RECEIPT_VERSION,
        "receipt_id": f"rcpt_{uid}",
        "submission_id": f"sub_{uid}",
        "run_id": _RUN_ID,
        "attempt_id": attempt_id,
        "org_id": "org_v15",
        "model_label": "frontier-v15-model",
        "task_id": task_id,
        "block_id": block_id,
        "objective": objective,
        "split": split,
        "artifact_sha256": _ARTIFACT_SHA,
        "artifact_bytes": 4096,
        "clock_period_ps": 1500,
        "dedup_hit": False,
        "passed": passed,
        "failed_gate": None if passed else "timing",
        "score_ticks": eff_ticks,
        "score": eff_ticks / 1000.0,
        "points": eff_ticks / 10.0,
        "metrics": (
            {"die_area_um2": 10000.0, "fmax_mhz": 500.0, "power_mw": 10.0} if passed else None
        ),
        "verifier_digest": _VERIFIER_DIGEST,
        "release_version": "1.5.0",
        "benchmark_release": "1.5.0",
        "task_corpus_version": "pd-tasks/1.5.0",
        "judge_version": "judge/1.5.0",
        "compat_profile": "strict",
        "legacy_compat_flags_active": [],
        "issued_at": "2026-12-27T12:00:00Z",
    }
    base.update(overrides)
    return base


def _v15_cert_from_receipts(
    public_receipts: list[dict[str, Any]],
    *,
    private_receipts: list[dict[str, Any]] | None = None,
    certification_class: str = "official",
    single_attempt_policy: bool = False,
    attempts_per_task: int | None = 2,
    **overrides: Any,
) -> dict[str, Any]:
    by_pub_task: dict[str, list[dict[str, Any]]] = {}
    for r in public_receipts:
        by_pub_task.setdefault(r["task_id"], []).append(r)

    digests = [
        {
            "task_id": r["task_id"],
            "attempt_id": r["attempt_id"],
            "receipt_sha256": sha256_prefixed(canonical_json_bytes(r)),
            "passed": r["passed"],
            "score_ticks": r["score_ticks"],
            "score": r["score"],
        }
        for r in sorted(public_receipts, key=lambda item: (item["task_id"], item["attempt_id"]))
    ]
    pub_task_count = len(by_pub_task)
    pub_passed_tasks = sum(
        1 for items in by_pub_task.values() if any(item["passed"] for item in items)
    )
    pub_passed_attempts = sum(1 for r in public_receipts if r["passed"])
    pub_mean_sum = sum(
        sum(item["score_ticks"] for item in items) / (1000.0 * len(items))
        for items in by_pub_task.values()
    )
    pub_best_sum = sum(
        max(item["score_ticks"] for item in items) / 1000.0 for items in by_pub_task.values()
    )
    pub_mean = round(pub_mean_sum / pub_task_count, 6)
    pub_best = round(pub_best_sum / pub_task_count, 6)
    pub_pass_1 = round(
        100.0
        * sum(
            sum(1 for item in items if item["passed"]) / len(items)
            for items in by_pub_task.values()
        )
        / pub_task_count,
        1,
    )
    pub_pass_k = round(100.0 * pub_passed_tasks / pub_task_count, 1)

    private_summary: dict[str, Any] | None = None
    split = "public"
    all_task_ids = set(by_pub_task.keys())
    if private_receipts:
        split = "all"
        by_priv_task: dict[str, list[dict[str, Any]]] = {}
        for r in private_receipts:
            by_priv_task.setdefault(r["task_id"], []).append(r)
        all_task_ids.update(by_priv_task.keys())
        priv_task_count = len(by_priv_task)
        priv_passed_tasks = sum(
            1 for items in by_priv_task.values() if any(item["passed"] for item in items)
        )
        priv_passed_attempts = sum(1 for r in private_receipts if r["passed"])
        priv_mean_sum = sum(
            sum(item["score_ticks"] for item in items) / (1000.0 * len(items))
            for items in by_priv_task.values()
        )
        priv_best_sum = sum(
            max(item["score_ticks"] for item in items) / 1000.0 for items in by_priv_task.values()
        )
        priv_mean = round(priv_mean_sum / priv_task_count, 6)
        priv_best = round(priv_best_sum / priv_task_count, 6)
        priv_pass_1 = round(
            100.0
            * sum(
                sum(1 for item in items if item["passed"]) / len(items)
                for items in by_priv_task.values()
            )
            / priv_task_count,
            1,
        )
        priv_pass_k = round(100.0 * priv_passed_tasks / priv_task_count, 1)
        priv_set_hash = sha256_prefixed(
            canonical_json_bytes(
                {
                    "receipt_sha256s": sorted(
                        sha256_prefixed(canonical_json_bytes(r)) for r in private_receipts
                    )
                }
            )
        )
        private_summary = {
            "task_count": priv_task_count,
            "attempt_count": len(private_receipts),
            "passed_count": priv_passed_tasks,
            "passed_attempts_count": priv_passed_attempts,
            "mean_score": priv_mean,
            "mean_points": round(priv_mean * 100.0, 4),
            "best_at_k_score": priv_best,
            "best_at_k_points": round(priv_best * 100.0, 4),
            "pass_at_1_pct": priv_pass_1,
            "pass_at_k_pct": priv_pass_k,
            "receipt_set_sha256": priv_set_hash,
        }
        task_count = pub_task_count + priv_task_count
        passed_count = pub_passed_tasks + priv_passed_tasks
        passed_attempts_count = pub_passed_attempts + priv_passed_attempts
        total_attempts = len(public_receipts) + len(private_receipts)
        all_mean = round((pub_mean_sum + priv_mean_sum) / task_count, 6)
        all_best = round((pub_best_sum + priv_best_sum) / task_count, 6)
        all_pass_1 = round(
            100.0
            * (
                sum(
                    sum(1 for item in items if item["passed"]) / len(items)
                    for items in by_pub_task.values()
                )
                + sum(
                    sum(1 for item in items if item["passed"]) / len(items)
                    for items in by_priv_task.values()
                )
            )
            / task_count,
            1,
        )
        all_pass_k = round(100.0 * passed_count / task_count, 1)
    else:
        task_count = pub_task_count
        passed_count = pub_passed_tasks
        passed_attempts_count = pub_passed_attempts
        total_attempts = len(public_receipts)
        all_mean = pub_mean
        all_best = pub_best
        all_pass_1 = pub_pass_1
        all_pass_k = pub_pass_k

    max_attempts = max(len(items) for items in by_pub_task.values())
    if private_receipts:
        by_priv: dict[str, int] = {}
        for r in private_receipts:
            by_priv[r["task_id"]] = by_priv.get(r["task_id"], 0) + 1
        max_attempts = max(max_attempts, max(by_priv.values()))

    first = public_receipts[0]
    roster_sha = sha256_prefixed("\n".join(sorted(all_task_ids)).encode("utf-8"))
    base: dict[str, Any] = {
        "certificate_version": RUN_CERTIFICATE_VERSION,
        "certificate_id": "cert_15151515151515151515151515151515",
        "run_id": first["run_id"],
        "org_id": first["org_id"],
        "org_tier": "official-eval" if certification_class == "official" else "community",
        "certification_class": certification_class,
        "model_label": first["model_label"],
        "split": split,
        "single_attempt_policy": single_attempt_policy,
        "run_created_at": "2026-12-27T11:00:00Z",
        "dedup_hit_count": 0,
        "prior_org_submissions_on_run_tasks": 0,
        "org_run_count": 1,
        "total_attempts": total_attempts,
        "max_attempts_per_task": max_attempts,
        "roster_sha256": roster_sha,
        "operator_voided_count": 0,
        "task_count": task_count,
        "passed_count": passed_count,
        "passed_attempts_count": passed_attempts_count,
        "mean_score": all_mean,
        "mean_points": round(all_mean * 100.0, 4),
        "best_at_k_score": all_best,
        "best_at_k_points": round(all_best * 100.0, 4),
        "pass_at_1_pct": all_pass_1,
        "pass_at_k_pct": all_pass_k,
        "public_30_mean_score": pub_mean,
        "public_30_mean_points": round(pub_mean * 100.0, 4),
        "public_30_best_at_k_score": pub_best,
        "public_30_best_at_k_points": round(pub_best * 100.0, 4),
        "public_30_pass_at_1_pct": pub_pass_1,
        "public_30_pass_at_k_pct": pub_pass_k,
        "per_objective": {
            "edap": {
                "task_count": task_count,
                "attempt_count": total_attempts,
                "passed_count": passed_count,
                "passed_attempts_count": passed_attempts_count,
                "mean_score": all_mean,
                "mean_points": round(all_mean * 100.0, 4),
                "best_at_k_score": all_best,
                "best_at_k_points": round(all_best * 100.0, 4),
                "pass_at_1_pct": all_pass_1,
                "pass_at_k_pct": all_pass_k,
            }
        },
        "receipt_digests": digests,
        "private_15_summary": private_summary,
        "verifier_digest": first["verifier_digest"],
        "release_version": first["release_version"],
        "benchmark_release": first["benchmark_release"],
        "task_corpus_version": first["task_corpus_version"],
        "judge_version": first["judge_version"],
        "compat_profile": first["compat_profile"],
        "legacy_compat_flags_active": [],
        "issued_at": "2026-12-27T12:30:00Z",
    }
    if attempts_per_task is not None:
        base["attempts_per_task"] = attempts_per_task
    base.update(overrides)
    return base


def _build_full_v15_receipts(
    *, include_private: bool = False
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build deterministic 30 public (60 episodes) + optional 30 private (60 episodes) receipts.

    Public split design pattern (30 blocks):
      - blocks 00..09 (10 blocks): both attempts pass with 0.80 and 0.60 (mean=0.70, best=0.80)
      - blocks 10..19 (10 blocks): att_0 fails (0.00), att_1 passes (0.50) (mean=0.25, best=0.50)
      - blocks 20..29 (10 blocks): both attempts fail (0.00, 0.00) (mean=0.00, best=0.00)
    Exact public stats:
      - mean@2 = (10*0.70 + 10*0.25 + 10*0.00) / 30 = 9.5 / 30 = 0.316667 (31.67 pts)
      - best@2 = (10*0.80 + 10*0.50 + 10*0.00) / 30 = 13.0 / 30 = 0.433333 (43.33 pts)
      - pass@1 (unbiased) = (10*1.0 + 10*0.5 + 10*0.0) / 30 = 15 / 30 = 50.0%
      - pass@2 = (10 + 10 + 0) / 30 = 20 / 30 = 66.7%

    Private split design pattern (30 blocks, 60 episodes):
      - blocks 00..19 (20 blocks): both attempts pass with 0.60 and 0.40 (mean=0.50, best=0.60)
      - blocks 20..29 (10 blocks): both attempts fail (0.00, 0.00) (mean=0.00, best=0.00)
    Exact private stats:
      - mean@2 = 10.0 / 30 = 0.333333 (33.33 pts), best@2 = 12.0 / 30 = 0.400000 (40.00 pts)
      - pass@1 = 66.7%, pass@2 = 66.7%, passed_count = 20, passed_attempts = 40
    Combined-60 (120 episodes):
      - mean@2 = 19.5 / 60 = 0.325000 (32.50 pts), best@2 = 25.0 / 60 = 0.416667 (41.67 pts)
      - pass@1 = 35.0 / 60 = 58.3%, pass@2 = 40 / 60 = 66.7%
    """
    pub: list[dict[str, Any]] = []
    for idx in range(30):
        bid = f"pub-{idx:02d}"
        if idx < 10:
            pair = [(True, 800), (True, 600)]
        elif idx < 20:
            pair = [(False, 0), (True, 500)]
        else:
            pair = [(False, 0), (False, 0)]
        for k_idx, (passed, ticks) in enumerate(pair):
            pub.append(
                _v15_receipt(
                    block_id=bid,
                    split="public",
                    attempt_id=f"att_{k_idx}",
                    passed=passed,
                    score_ticks=ticks,
                )
            )

    priv: list[dict[str, Any]] = []
    if include_private:
        for idx in range(30):
            bid = f"priv-{idx:02d}"
            # 20 pass both (0.60, 0.40), 10 fail both
            pair = [(True, 600), (True, 400)] if idx < 20 else [(False, 0), (False, 0)]
            for k_idx, (passed, ticks) in enumerate(pair):
                priv.append(
                    _v15_receipt(
                        block_id=bid,
                        split="private",
                        attempt_id=f"att_{k_idx}",
                        passed=passed,
                        score_ticks=ticks,
                        metrics=None,
                    )
                )
    return pub, priv


# ---------------------------------------------------------------------------
# contract.py & crypto.py tests
# ---------------------------------------------------------------------------


def test_v15_contract_constants_and_backward_compatibility() -> None:
    assert PUBLIC_TASK_COUNTS == {"1.0": 120, "1.1": 120, "1.2": 108, "1.5": 30}
    assert PRIVATE_TASK_COUNTS == {"1.0": 60, "1.1": 60, "1.2": 60, "1.5": 30}
    assert RELEASE_OBJECTIVES["1.2"] == ("area", "edap", "fmax", "power")
    assert RELEASE_OBJECTIVES["1.5"] == ("edap",)
    assert RELEASE_ATTEMPTS_PER_TASK["1.2"] == 1
    assert RELEASE_ATTEMPTS_PER_TASK["1.5"] == 2
    assert "1.5" in RELEASE_API_URLS
    assert release_spec("1.5.2") == release_spec("1.5.0")


def test_v15_receipt_validation_edap_only_and_attempt_id() -> None:
    priv, key = _make_keypair()

    # Valid v1.5 EDAP receipt passes (including private receipts with redacted metrics=None).
    ok_doc = _sign(priv, key.key_id, "receipt", _v15_receipt())
    verify_signed_document(ok_doc, [key], expected_kind="receipt")
    ok_priv_redacted = _sign(
        priv, key.key_id, "receipt", _v15_receipt(split="private", metrics=None)
    )
    verify_signed_document(ok_priv_redacted, [key], expected_kind="receipt")
    with pytest.raises(ReceiptVerificationError, match="passed public receipt must include"):
        verify_signed_document(
            _sign(priv, key.key_id, "receipt", _v15_receipt(split="public", metrics=None)),
            [key],
            expected_kind="receipt",
        )
    with pytest.raises(ReceiptVerificationError, match="private receipt metrics must be null"):
        verify_signed_document(
            _sign(priv, key.key_id, "receipt", _v15_receipt(split="private", metrics="bad")),
            [key],
            expected_kind="receipt",
        )

    # Non-EDAP objectives rejected on v1.5.
    for bad_obj in ("area", "fmax", "power"):
        bad_payload = _v15_receipt(
            objective=bad_obj,
            clock_period_ps=None if bad_obj in ("area", "power") else 1500,
        )
        with pytest.raises(ReceiptVerificationError, match="invalid objective"):
            verify_signed_document(
                _sign(priv, key.key_id, "receipt", bad_payload), [key], expected_kind="receipt"
            )

    # Empty or null attempt_id rejected on v1.5.
    for bad_att in (None, "", "   "):
        with pytest.raises(ReceiptVerificationError, match="attempt_id"):
            verify_signed_document(
                _sign(priv, key.key_id, "receipt", _v15_receipt(attempt_id=bad_att)),
                [key],
                expected_kind="receipt",
            )

    # Mismatched task_corpus_version rejected on v1.5.
    with pytest.raises(ReceiptVerificationError, match="requires task_corpus_version"):
        verify_signed_document(
            _sign(
                priv,
                key.key_id,
                "receipt",
                _v15_receipt(task_corpus_version="pd-tasks/1.2.1"),
            ),
            [key],
            expected_kind="receipt",
        )

    # verify_submission_receipt enforces expected_attempt_id when supplied.
    payload = _v15_receipt(attempt_id="att_1")
    sub = {
        "submission_id": payload["submission_id"],
        "task_id": payload["task_id"],
        "passed": payload["passed"],
        "failed_gate": payload["failed_gate"],
        "score_ticks": payload["score_ticks"],
        "score": payload["score"],
        "points": payload["points"],
        "metrics": payload["metrics"],
        "verifier_digest": payload["verifier_digest"],
        "receipt": _sign(priv, key.key_id, "receipt", payload),
    }
    verify_submission_receipt(sub, [key], expected_attempt_id="att_1", expected_release="1.5.0")
    with pytest.raises(ReceiptVerificationError, match="attempt_id disagrees"):
        verify_submission_receipt(sub, [key], expected_attempt_id="att_0", expected_release="1.5.0")


def test_v15_official_certificates_public_and_all_plus_negative_gates() -> None:
    priv, key = _make_keypair()
    pub, priv_rcpts = _build_full_v15_receipts(include_private=True)

    # 1. Valid official split="public" (30 tasks x 2 attempts = 60 receipts).
    pub_cert = _v15_cert_from_receipts(pub)
    verify_signed_document(
        _sign(priv, key.key_id, "run_certificate", pub_cert),
        [key],
        expected_kind="run_certificate",
    )

    # 2. Valid official split="all" (30 public x 2 + 30 private x 2 = 60 tasks, 120 episodes).
    all_cert = _v15_cert_from_receipts(pub, private_receipts=priv_rcpts)
    verify_signed_document(
        _sign(priv, key.key_id, "run_certificate", all_cert),
        [key],
        expected_kind="run_certificate",
    )

    # Negative 1: duplicate (task_id, attempt_id) rejected.
    dup_att = json.loads(json.dumps(pub_cert))
    dup_att["receipt_digests"][1]["attempt_id"] = dup_att["receipt_digests"][0]["attempt_id"]
    with pytest.raises(ReceiptVerificationError, match=r"duplicate \(task_id, attempt_id\)"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", dup_att), [key])

    # Negative 2: duplicate receipt_sha256 rejected.
    dup_sha = json.loads(json.dumps(pub_cert))
    dup_sha["receipt_digests"][1]["receipt_sha256"] = dup_sha["receipt_digests"][0][
        "receipt_sha256"
    ]
    with pytest.raises(ReceiptVerificationError, match="duplicate receipt_sha256"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", dup_sha), [key])

    # Negative 3: >2 attempts for a single task rejected.
    extra_att = json.loads(json.dumps(pub_cert))
    extra_att["receipt_digests"].append(
        {
            "task_id": "pub-00-edap",
            "attempt_id": "att_2",
            "receipt_sha256": sha256_prefixed(b"third-attempt"),
            "passed": True,
            "score_ticks": 700,
            "score": 0.7,
        }
    )
    extra_att["total_attempts"] = 61
    extra_att["max_attempts_per_task"] = 3
    with pytest.raises(ReceiptVerificationError, match="more than 2 attempts"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", extra_att), [key])

    # Negative 4: official v1.5 cert missing one attempt (59 receipts across 30 tasks) rejected.
    short_pub = [
        r for r in pub if not (r["task_id"] == "pub-00-edap" and r["attempt_id"] == "att_1")
    ]
    short_cert = _v15_cert_from_receipts(short_pub)
    with pytest.raises(ReceiptVerificationError, match="requires 2 attempts per task"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", short_cert), [key])

    # Negative 5: official v1.5 cert with single_attempt_policy=True rejected.
    bad_pol = _v15_cert_from_receipts(pub, single_attempt_policy=True, attempts_per_task=2)
    with pytest.raises(ReceiptVerificationError, match="single_attempt_policy=true"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pol), [key])

    # Negative 6: non-EDAP objective in per_objective rejected on v1.5.
    bad_obj = json.loads(json.dumps(pub_cert))
    bad_obj["per_objective"] = {"area": bad_obj["per_objective"]["edap"]}
    with pytest.raises(ReceiptVerificationError, match="invalid per_objective entry: 'area'"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_obj), [key])

    # Negative 7: official split="all" with wrong private task count (29 or 15 != 30) rejected.
    short_priv = [r for r in priv_rcpts if r["block_id"] != "priv-29"]
    bad_priv_cert = _v15_cert_from_receipts(pub, private_receipts=short_priv)
    with pytest.raises(ReceiptVerificationError, match="requires 30 public and 30 private tasks"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_priv_cert), [key])

    legacy_15_priv = [r for r in priv_rcpts if int(r["block_id"].split("-")[1]) < 15]
    bad_15_cert = _v15_cert_from_receipts(pub, private_receipts=legacy_15_priv)
    with pytest.raises(ReceiptVerificationError, match="requires 30 public and 30 private tasks"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_15_cert), [key])

    # Negative 8: official split="all" with inconsistent total_attempts (90 or 125 != 120) rejected.
    low_tot = json.loads(json.dumps(all_cert))
    low_tot["total_attempts"] = 90
    with pytest.raises(
        ReceiptVerificationError, match=r"invalid private_15_summary\.attempt_count"
    ):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", low_tot), [key])

    extra_all = json.loads(json.dumps(all_cert))
    extra_all["total_attempts"] = 125
    with pytest.raises(ReceiptVerificationError, match="requires total_attempts == 120"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", extra_all), [key])

    # Negative 9 (P1-1): extra uncleared attempts (best-2-of-50) rejected on official v1.5.
    extra_pub = json.loads(json.dumps(pub_cert))
    extra_pub["total_attempts"] = 500
    extra_pub["max_attempts_per_task"] = 50
    with pytest.raises(ReceiptVerificationError, match="requires total_attempts == 60"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", extra_pub), [key])

    # Valid cleared attempt on official v1.5 public and split="all" accepted.
    cleared_pub = json.loads(json.dumps(pub_cert))
    cleared_pub["cleared_public_attempts"] = 1
    cleared_pub["total_attempts"] = 61
    cleared_pub["max_attempts_per_task"] = 3
    verify_signed_document(_sign(priv, key.key_id, "run_certificate", cleared_pub), [key])

    cleared_all = json.loads(json.dumps(all_cert))
    cleared_all["cleared_private_attempts"] = 2
    cleared_all["total_attempts"] = 122
    cleared_all["max_attempts_per_task"] = 4
    verify_signed_document(_sign(priv, key.key_id, "run_certificate", cleared_all), [key])

    # Negative 10 (P1-2): missing attempts_per_task or private attempt_count rejected on official.
    no_k_pub = json.loads(json.dumps(pub_cert))
    del no_k_pub["attempts_per_task"]
    with pytest.raises(ReceiptVerificationError, match="requires attempts_per_task=2"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", no_k_pub), [key])

    no_priv_att = json.loads(json.dumps(all_cert))
    del no_priv_att["private_15_summary"]["attempt_count"]
    with pytest.raises(
        ReceiptVerificationError, match=r"requires private_15_summary\.attempt_count == 60"
    ):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", no_priv_att), [key])

    # Negative 11 (P1-5): non-EDAP task_id smuggled under per_objective={"edap": ...} rejected.
    smuggled = json.loads(json.dumps(pub_cert))
    smuggled["receipt_digests"][0]["task_id"] = "pub-00-area"
    with pytest.raises(ReceiptVerificationError, match=r"not allowed for release 1\.5\.0"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", smuggled), [key])

    # Negative 12 (P2-1/P2-2): passed_attempts_count outside tight bounds rejected.
    bad_pa = json.loads(json.dumps(all_cert))
    bad_pa["passed_attempts_count"] = 0
    with pytest.raises(ReceiptVerificationError, match="passed_attempts_count"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pa), [key])

    over_pa = json.loads(json.dumps(all_cert))
    # 30 public passing attempts + 20 passing private tasks * k=2 -> max 70 (not 71).
    over_pa["passed_attempts_count"] = 71
    with pytest.raises(ReceiptVerificationError, match="passed_attempts_count"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", over_pa), [key])

    # Negative 13 (P1-1): missing k=2 fields or unpaired best_at_k_points rejected.
    pts_only = json.loads(json.dumps(pub_cert))
    pts_only["certification_class"] = "self_reported"
    del pts_only["best_at_k_score"]
    pts_only["best_at_k_points"] = 100.0
    with pytest.raises(ReceiptVerificationError, match="must include both best_at_k_score"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", pts_only), [key])

    missing_best_off = json.loads(json.dumps(pub_cert))
    del missing_best_off["best_at_k_score"]
    del missing_best_off["best_at_k_points"]
    with pytest.raises(ReceiptVerificationError, match="requires both best_at_k_score"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", missing_best_off), [key])

    missing_priv_best = json.loads(json.dumps(all_cert))
    missing_priv_best["certification_class"] = "self_reported"
    del missing_priv_best["private_15_summary"]["best_at_k_score"]
    del missing_priv_best["private_15_summary"]["best_at_k_points"]
    missing_priv_best["best_at_k_score"] = 1.0
    missing_priv_best["best_at_k_points"] = 100.0
    missing_priv_best["per_objective"]["edap"]["best_at_k_score"] = 1.0
    missing_priv_best["per_objective"]["edap"]["best_at_k_points"] = 100.0
    with pytest.raises(
        ReceiptVerificationError, match=r"requires private_15_summary\.best_at_k_score"
    ):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", missing_priv_best), [key])

    # Negative 14 (P1-2): forged pass_at_k_pct / pass_at_1_pct rejected.
    bad_pk = json.loads(json.dumps(all_cert))
    bad_pk["pass_at_k_pct"] = 100.0
    with pytest.raises(ReceiptVerificationError, match="pass_at_k_pct"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pk), [key])

    bad_p1 = json.loads(json.dumps(all_cert))
    bad_p1["pass_at_1_pct"] = 66.0
    bad_p1["per_objective"]["edap"]["pass_at_1_pct"] = 66.0
    with pytest.raises(ReceiptVerificationError, match="pass_at_1_pct disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_p1), [key])

    bad_pub_p1 = json.loads(json.dumps(pub_cert))
    bad_pub_p1["public_30_pass_at_1_pct"] = 60.0
    with pytest.raises(ReceiptVerificationError, match="public_30_pass_at_1_pct disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pub_p1), [key])

    # Negative 15 (P1-3): impossible private aggregates (0 passed with mean>0; best > k*mean).
    zero_pass_hi_mean = json.loads(json.dumps(all_cert))
    zero_pass_hi_mean["passed_count"] = 20
    zero_pass_hi_mean["passed_attempts_count"] = 30
    zero_pass_hi_mean["pass_at_1_pct"] = 25.0
    zero_pass_hi_mean["pass_at_k_pct"] = 33.3
    zero_pass_hi_mean["private_15_summary"]["passed_count"] = 0
    zero_pass_hi_mean["private_15_summary"]["passed_attempts_count"] = 0
    zero_pass_hi_mean["private_15_summary"]["pass_at_1_pct"] = 0.0
    zero_pass_hi_mean["private_15_summary"]["pass_at_k_pct"] = 0.0
    zero_pass_hi_mean["private_15_summary"]["mean_score"] = 0.9
    zero_pass_hi_mean["private_15_summary"]["mean_points"] = 90.0
    zero_pass_hi_mean["private_15_summary"]["best_at_k_score"] = 0.9
    zero_pass_hi_mean["private_15_summary"]["best_at_k_points"] = 90.0
    zero_pass_hi_mean["mean_score"] = round((9.5 + 27.0) / 60.0, 6)
    zero_pass_hi_mean["mean_points"] = round(zero_pass_hi_mean["mean_score"] * 100.0, 4)
    zero_pass_hi_mean["best_at_k_score"] = round((13.0 + 27.0) / 60.0, 6)
    zero_pass_hi_mean["best_at_k_points"] = round(zero_pass_hi_mean["best_at_k_score"] * 100.0, 4)
    zero_pass_hi_mean["per_objective"]["edap"].update(
        {
            "passed_count": 20,
            "passed_attempts_count": 30,
            "mean_score": zero_pass_hi_mean["mean_score"],
            "mean_points": zero_pass_hi_mean["mean_points"],
            "best_at_k_score": zero_pass_hi_mean["best_at_k_score"],
            "best_at_k_points": zero_pass_hi_mean["best_at_k_points"],
            "pass_at_1_pct": 25.0,
            "pass_at_k_pct": 33.3,
        }
    )
    with pytest.raises(ReceiptVerificationError, match="mean_score impossible for passed_count"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", zero_pass_hi_mean), [key])

    impossible_best_pass = json.loads(json.dumps(all_cert))
    impossible_best_pass["private_15_summary"]["best_at_k_score"] = 0.70
    impossible_best_pass["private_15_summary"]["best_at_k_points"] = 70.0
    impossible_best_pass["best_at_k_score"] = round((13.0 + 21.0) / 60.0, 6)
    impossible_best_pass["best_at_k_points"] = round(
        impossible_best_pass["best_at_k_score"] * 100.0, 4
    )
    impossible_best_pass["per_objective"]["edap"]["best_at_k_score"] = impossible_best_pass[
        "best_at_k_score"
    ]
    impossible_best_pass["per_objective"]["edap"]["best_at_k_points"] = impossible_best_pass[
        "best_at_k_points"
    ]
    with pytest.raises(
        ReceiptVerificationError, match="best_at_k_score impossible for passed_count"
    ):
        verify_signed_document(
            _sign(priv, key.key_id, "run_certificate", impossible_best_pass), [key]
        )

    impossible_best_k = json.loads(json.dumps(all_cert))
    # mean=0.25, best=0.60: best*30=18 <= passed(20), yet best(0.60) > 2*mean(0.50).
    impossible_best_k["private_15_summary"]["mean_score"] = 0.25
    impossible_best_k["private_15_summary"]["mean_points"] = 25.0
    impossible_best_k["private_15_summary"]["best_at_k_score"] = 0.60
    impossible_best_k["private_15_summary"]["best_at_k_points"] = 60.0
    impossible_best_k["mean_score"] = round((9.5 + 7.5) / 60.0, 6)
    impossible_best_k["mean_points"] = round(impossible_best_k["mean_score"] * 100.0, 4)
    impossible_best_k["best_at_k_score"] = round((13.0 + 18.0) / 60.0, 6)
    impossible_best_k["best_at_k_points"] = round(impossible_best_k["best_at_k_score"] * 100.0, 4)
    impossible_best_k["per_objective"]["edap"].update(
        {
            "mean_score": impossible_best_k["mean_score"],
            "mean_points": impossible_best_k["mean_points"],
            "best_at_k_score": impossible_best_k["best_at_k_score"],
            "best_at_k_points": impossible_best_k["best_at_k_points"],
        }
    )
    with pytest.raises(ReceiptVerificationError, match=r"best_at_k_score .* exceeds 2\*mean_score"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", impossible_best_k), [key])

    # Negative 16: self_reported attempt_count > total_attempts - pub_digests rejected.
    huge_priv_att = json.loads(json.dumps(all_cert))
    huge_priv_att["certification_class"] = "self_reported"
    huge_priv_att["private_15_summary"]["attempt_count"] = 10000
    with pytest.raises(
        ReceiptVerificationError, match=r"invalid private_15_summary\.attempt_count"
    ):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", huge_priv_att), [key])

    # Negative 17: inconsistent private passed_attempts_count or best_at_k_score < mean_score.
    bad_priv_pa = json.loads(json.dumps(all_cert))
    bad_priv_pa["private_15_summary"]["passed_attempts_count"] = 39
    with pytest.raises(ReceiptVerificationError, match="passed_attempts_count"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_priv_pa), [key])

    bad_best = json.loads(json.dumps(pub_cert))
    bad_best["best_at_k_score"] = 0.1
    bad_best["best_at_k_points"] = 10.0
    with pytest.raises(
        ReceiptVerificationError, match="best_at_k_score cannot be below mean_score"
    ):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_best), [key])


def test_v15_contract_downgrade_malformed_release_and_task_binding_rejected() -> None:
    priv, key = _make_keypair()

    # P1-3: release_version="1.5.0" + benchmark_release="1.2.1" downgrade rejected.
    downgrade = _v15_receipt(
        release_version="1.5.0",
        benchmark_release="1.2.1",
        task_corpus_version="pd-tasks/1.2.1",
        objective="area",
        clock_period_ps=None,
    )
    with pytest.raises(ReceiptVerificationError, match="minor version disagrees"):
        verify_signed_document(_sign(priv, key.key_id, "receipt", downgrade), [key])

    # P1-4: malformed prerelease tags fail closed instead of falling back.
    for bad_rel in ("1.2.1-rc1", "1.5.0-rc1", "9.9.9"):
        bad_payload = _v15_receipt(
            release_version=bad_rel,
            benchmark_release=bad_rel,
            task_corpus_version=None,
        )
        with pytest.raises(ReceiptVerificationError, match="unsupported or invalid release"):
            verify_signed_document(_sign(priv, key.key_id, "receipt", bad_payload), [key])

    # P1-5: receipt task_id must match f"{block_id}-{objective}".
    bad_bind = _v15_receipt(block_id="pub-00", objective="edap", task_id="pub-99-edap")
    with pytest.raises(ReceiptVerificationError, match="disagrees with block_id"):
        verify_signed_document(_sign(priv, key.key_id, "receipt", bad_bind), [key])


# ---------------------------------------------------------------------------
# summarize.py k=2 metrics & design-clustered CI tests
# ---------------------------------------------------------------------------


def test_summarize_v15_edap_k2_metrics_strict_and_clustered_ci(tmp_path: Path) -> None:
    priv, key = _make_keypair()
    pub, priv_rcpts = _build_full_v15_receipts(include_private=True)

    # Full public-30 x k=2 (60 receipts) + official cert -> passes --strict.
    d_pub = tmp_path / "v15_pub"
    d_pub.mkdir()
    for r in pub:
        (d_pub / f"{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    cert_pub = _v15_cert_from_receipts(pub)
    (d_pub / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", cert_pub)), encoding="utf-8"
    )

    summary = summarize_receipts_dir(d_pub, [key], strict=True, pinned=True, n_boot=400, seed=42)
    assert summary["mode"] == "certified_official"
    assert summary["complete"] is True
    assert summary["objectives"] == ["edap"]
    assert summary["attempts_per_task"] == 2
    assert summary["public_count"] == 30
    assert summary["public_task_count"] == 30
    assert summary["public_attempt_count"] == 60
    assert summary["expected_public_attempts"] == 60
    assert list(summary["per_objective"].keys()) == ["edap"]

    ps = summary["public"]
    assert ps["task_count"] == 30
    assert ps["attempt_count"] == 60
    assert ps["blocks_covered"] == 30
    assert ps["passed_count"] == 20
    assert ps["passed_attempt_count"] == 30
    assert ps["mean_at_k_score"] == pytest.approx(9.5 / 30.0, abs=1e-6)
    assert ps["mean_at_k_points"] == 31.67
    assert ps["best_at_k_score"] == pytest.approx(13.0 / 30.0, abs=1e-6)
    assert ps["best_at_k_points"] == 43.33
    assert ps["pass_at_1_pct"] == 50.0
    assert ps["pass_at_k_pct"] == 66.7
    assert ps["ci95_informative"] is True
    assert ps["ci95_low_points"] < ps["mean_points"] < ps["ci95_high_points"]
    assert (
        ps["best_at_k_ci95_low_points"] < ps["best_at_k_points"] < ps["best_at_k_ci95_high_points"]
    )

    # P2-11: Verify exact design-clustered CI against independent reference (and != unclustered).
    block_means = [70.0] * 10 + [25.0] * 10 + [0.0] * 10
    rng = random.Random(42)
    ref_clustered = sorted(
        round(sum(block_means[rng.randrange(30)] for _ in range(30)) / 30.0, 2) for _ in range(400)
    )
    assert (ps["ci95_low_points"], ps["ci95_high_points"]) == (
        ref_clustered[400 // 40],
        ref_clustered[-1 - 400 // 40],
    )
    raw_attempts = [80.0, 60.0] * 10 + [0.0, 50.0] * 10 + [0.0, 0.0] * 10
    rng_flat = random.Random(42)
    ref_flat = sorted(
        round(sum(raw_attempts[rng_flat.randrange(60)] for _ in range(60)) / 60.0, 2)
        for _ in range(400)
    )
    assert (ps["ci95_low_points"], ps["ci95_high_points"]) != (
        ref_flat[400 // 40],
        ref_flat[-1 - 400 // 40],
    )

    # Table formatting renders EDAP-only k=2 cleanly without KeyError on absent objectives.
    table = format_summary_table(summary)
    assert "COMPLETE (30/30 tasks, 60/60 attempts, k=2)" in table
    assert "Mean@2" in table and "Best@2" in table and "Pass@1" in table and "Pass@2" in table
    assert "edap" in table
    assert "area" not in table and "fmax" not in table and "power" not in table

    # Full 60 designs (60 public + 60 private = 120 episodes) -> combined clustered CI over 60.
    d_all = tmp_path / "v15_all"
    d_all.mkdir()
    for r in [*pub, *priv_rcpts]:
        (d_all / f"{r['split']}_{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    cert_all = _v15_cert_from_receipts(pub, private_receipts=priv_rcpts)
    (d_all / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", cert_all)), encoding="utf-8"
    )
    sum_all = summarize_receipts_dir(d_all, [key], strict=True, pinned=True, n_boot=400, seed=42)
    assert sum_all["verified_receipt_count"] == 120
    assert sum_all["private_15_task_count"] == 30
    assert sum_all["private_15_summary"]["task_count"] == 30
    assert sum_all["private_15_summary"]["attempt_count"] == 60
    assert sum_all["private_15_summary"]["passed_count"] == 20
    assert sum_all["all"]["task_count"] == 60
    assert sum_all["all"]["attempt_count"] == 120
    assert sum_all["all"]["blocks_covered"] == 60
    assert sum_all["all"]["mean_at_k_score"] == pytest.approx(19.5 / 60.0, abs=1e-6)
    assert sum_all["all"]["best_at_k_score"] == pytest.approx(25.0 / 60.0, abs=1e-6)
    assert sum_all["all"]["pass_at_1_pct"] == 58.3
    assert sum_all["all"]["pass_at_k_pct"] == 66.7
    assert sum_all["all"]["ci95_informative"] is True
    all_table = format_summary_table(sum_all)
    assert "all" in all_table
    assert "Private: 33.33 pts (20/30 tasks passed, 60 attempts)" in all_table

    # Lab view: 60 public receipts + split="all" cert (no private receipts on disk) works --strict.
    d_lab_all = tmp_path / "v15_lab_all"
    d_lab_all.mkdir()
    for r in pub:
        (d_lab_all / f"{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    (d_lab_all / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", cert_all)), encoding="utf-8"
    )
    lab_sum = summarize_receipts_dir(
        d_lab_all, [key], strict=True, pinned=True, n_boot=400, seed=42
    )
    assert lab_sum["private_15_summary"]["task_count"] == 30
    assert lab_sum["private_15_summary"]["attempt_count"] == 60
    assert lab_sum["private_15_summary"]["passed_attempt_count"] == 40
    assert lab_sum["private_15_summary"]["best_at_k_score"] == 0.4
    assert "Certified Combined: 32.50 pts" in format_summary_table(lab_sum)

    # P1-4: --strict rejects cert whose private best_at_k_score disagrees with local priv receipts.
    d_priv_best_lie = tmp_path / "v15_priv_best_lie"
    d_priv_best_lie.mkdir()
    for r in [*pub, *priv_rcpts]:
        fname = f"{r['split']}_{r['task_id']}.{r['attempt_id']}.receipt.json"
        (d_priv_best_lie / fname).write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    lying_cert = json.loads(json.dumps(cert_all))
    lying_cert["private_15_summary"]["best_at_k_score"] = 0.5
    lying_cert["private_15_summary"]["best_at_k_points"] = 50.0
    lying_cert["best_at_k_score"] = round((13.0 + 15.0) / 60.0, 6)
    lying_cert["best_at_k_points"] = round(lying_cert["best_at_k_score"] * 100.0, 4)
    lying_cert["per_objective"]["edap"]["best_at_k_score"] = lying_cert["best_at_k_score"]
    lying_cert["per_objective"]["edap"]["best_at_k_points"] = lying_cert["best_at_k_points"]
    (d_priv_best_lie / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", lying_cert)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match=r"private_15_summary\.best_at_k_score disagrees"):
        summarize_receipts_dir(d_priv_best_lie, [key], strict=True, pinned=True)

    # P0-1 Trigger A: swapping a private receipt (same pass count!) rejected by --strict.
    d_priv_swap = tmp_path / "v15_priv_swap"
    d_priv_swap.mkdir()
    for r in pub:
        (d_priv_swap / f"pub_{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    swapped_priv = list(priv_rcpts)
    swapped_priv[0] = _v15_receipt(
        block_id="priv-00",
        split="private",
        attempt_id="att_0",
        passed=True,
        score_ticks=990,
    )
    for r in swapped_priv:
        (d_priv_swap / f"priv_{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    (d_priv_swap / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", cert_all)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match="receipt_set_sha256 disagrees"):
        summarize_receipts_dir(d_priv_swap, [key], strict=True, pinned=True)

    # P0-1 Trigger B: sneaking private receipts alongside a split="public" cert rejected.
    d_priv_sneak = tmp_path / "v15_priv_sneak"
    d_priv_sneak.mkdir()
    for r in [*pub, priv_rcpts[0]]:
        (d_priv_sneak / f"{r['split']}_{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    (d_priv_sneak / "run_certificate.json").write_text(
        json.dumps(_sign(priv, key.key_id, "run_certificate", cert_pub)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match="no private_15_summary"):
        summarize_receipts_dir(d_priv_sneak, [key], strict=True, pinned=True)

    # P1-6: partial private receipts use one consistent denominator (best@2 >= mean@2).
    d_priv_part = tmp_path / "v15_priv_partial"
    d_priv_part.mkdir()
    for r in priv_rcpts[:10]:  # 5 of 30 private tasks, all passing with 0.60/0.40
        (d_priv_part / f"{r['task_id']}.{r['attempt_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    part_priv = summarize_receipts_dir(d_priv_part, [key], strict=False, pinned=True)[
        "private_15_summary"
    ]
    assert part_priv["mean_score"] == pytest.approx((5 * 0.5) / 30.0, abs=1e-6)
    assert part_priv["best_at_k_score"] == pytest.approx((5 * 0.6) / 30.0, abs=1e-6)
    assert part_priv["best_at_k_score"] >= part_priv["mean_score"]
    assert part_priv["present_mean_score"] == pytest.approx(0.5, abs=1e-6)
    assert part_priv["present_best_at_k_score"] == pytest.approx(0.6, abs=1e-6)

    # Negative: 30 tasks with only 1 attempt each (30 receipts) is NOT complete and fails --strict.
    d_half = tmp_path / "v15_half"
    d_half.mkdir()
    for r in [x for x in pub if x["attempt_id"] == "att_0"]:
        (d_half / f"{r['task_id']}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r)), encoding="utf-8"
        )
    half_sum = summarize_receipts_dir(d_half, [key], strict=False, pinned=True)
    assert half_sum["complete"] is False
    assert half_sum["public"]["ci95_informative"] is False
    with pytest.raises(SummarizeError, match="requires all 30 public tasks x 2 attempts"):
        summarize_receipts_dir(d_half, [key], strict=True, pinned=True)

    # Negative: duplicate (task_id, attempt_id) rejected.
    d_dup = tmp_path / "v15_dup"
    d_dup.mkdir()
    r_a = _v15_receipt(block_id="pub-00", attempt_id="att_0", score_ticks=700)
    r_b = _v15_receipt(block_id="pub-00", attempt_id="att_0", score_ticks=750)
    (d_dup / "a.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", r_a)), encoding="utf-8"
    )
    (d_dup / "b.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", r_b)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match=r"duplicate receipts for \(task_id, attempt_id\)"):
        summarize_receipts_dir(d_dup, [key])

    # Negative: 3 attempts for same task rejected on v1.5 (k=2).
    d_three = tmp_path / "v15_three"
    d_three.mkdir()
    for att in ("att_0", "att_1", "att_2"):
        r_i = _v15_receipt(block_id="pub-00", attempt_id=att)
        (d_three / f"{att}.receipt.json").write_text(
            json.dumps(_sign(priv, key.key_id, "receipt", r_i)), encoding="utf-8"
        )
    with pytest.raises(SummarizeError, match=r"too many attempts for task\(s\) \(max 2\)"):
        summarize_receipts_dir(d_three, [key])

    # Negative: swapping attempt_1's local receipt fails cert-vs-receipt binding.
    swapped = _v15_receipt(block_id="pub-00", attempt_id="att_1", score_ticks=990)
    (d_pub / "pub-00-edap.att_1.receipt.json").write_text(
        json.dumps(_sign(priv, key.key_id, "receipt", swapped)), encoding="utf-8"
    )
    with pytest.raises(SummarizeError, match="receipt_digests do not match"):
        summarize_receipts_dir(d_pub, [key], strict=False, pinned=True)


# ---------------------------------------------------------------------------
# api.py, artifacts.py & cli.py multi-attempt k=2 tests
# ---------------------------------------------------------------------------


def test_api_create_run_release_aware_policy_and_validation() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.read().decode("utf-8"))
        seen_bodies.append(body)
        return httpx.Response(
            200,
            json={
                "run_id": _RUN_ID,
                "model_label": body["model_label"],
                "split": body["split"],
                "single_attempt_policy": body["single_attempt_policy"],
                "expected_task_count": 30,
                **(
                    {"attempts_per_task": body["attempts_per_task"]}
                    if "attempts_per_task" in body
                    else {}
                ),
            },
        )

    transport = httpx.MockTransport(handler)
    with HostedGradingClient(
        base_url="http://testserver", release="1.5.0", api_key="fc_test", transport=transport
    ) as client_v15:
        client_v15.create_run(model_label="m15")
        assert seen_bodies[-1] == {
            "model_label": "m15",
            "split": "public",
            "single_attempt_policy": False,
            "attempts_per_task": 2,
            "metadata": {},
        }
        with pytest.raises(ApiError, match="attempts_per_task must be a positive integer"):
            client_v15.create_run(model_label="m15", attempts_per_task=0)
        with pytest.raises(ApiError, match="requires attempts_per_task=2"):
            client_v15.create_run(model_label="m15", attempts_per_task=3)
        with pytest.raises(ApiError, match="requires attempts_per_task=2"):
            client_v15.create_run(model_label="m15", attempts_per_task=1)
        with pytest.raises(ApiError, match="requires single_attempt_policy=False"):
            client_v15.create_run(model_label="m15", single_attempt_policy=True)
        with pytest.raises(ApiError, match="conflicts with attempts_per_task"):
            client_v15.create_run(
                model_label="m15", single_attempt_policy=True, attempts_per_task=2
            )

    with HostedGradingClient(
        base_url="http://testserver", release="1.2.1", api_key="fc_test", transport=transport
    ) as client_v12:
        client_v12.create_run(model_label="m12")
        assert seen_bodies[-1] == {
            "model_label": "m12",
            "split": "public",
            "single_attempt_policy": True,
            "metadata": {},
        }
        # P1-10: v1.2 single_attempt_policy=False preserves legacy payload (no attempts_per_task).
        client_v12.create_run(model_label="m12", single_attempt_policy=False)
        assert seen_bodies[-1] == {
            "model_label": "m12",
            "split": "public",
            "single_attempt_policy": False,
            "metadata": {},
        }
        with pytest.raises(ApiError, match="requires attempts_per_task=1"):
            client_v12.create_run(model_label="m12", attempts_per_task=2)
        with pytest.raises(ApiError, match="conflicts with attempts_per_task"):
            client_v12.create_run(
                model_label="m12", single_attempt_policy=False, attempts_per_task=1
            )

    # P1-B: unknown/malformed release in HostedGradingClient.create_run fails closed.
    with (
        HostedGradingClient(
            base_url="http://testserver",
            release="1.5.0-rc1",
            api_key="fc_test",
            transport=transport,
        ) as client_bad,
        pytest.raises(ApiError, match="unsupported or invalid release") as exc_info,
    ):
        client_bad.create_run(model_label="m_bad")
    assert exc_info.value.code == "INVALID_RELEASE"


def test_cli_submit_k2_harbor_job_with_out_dir_no_collisions(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two k=2 trials with identical ODB bytes must not collide or share cache."""
    priv, key = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")

    job = tmp_path / "k2_job"
    odb_bytes = b"IDENTICAL-ODB-BYTES-ACROSS-ATTEMPTS"
    odb_sha = "sha256:" + hashlib.sha256(odb_bytes).hexdigest()

    # Deliberately include a traversal-like attempt_id on trial 2 to verify filename sanitization.
    for dir_name, att_id in (("cva6-core-edap__k0", "att_k0"), ("cva6-core-edap__k1", "../att/k1")):
        pending = job / dir_name / "verifier" / "pending_submission"
        pending.mkdir(parents=True)
        (pending / "routed.odb").write_bytes(odb_bytes)
        (pending / "submission_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": PENDING_SUBMISSION_SCHEMA,
                    "release_version": "1.5.0",
                    "task_id": "cva6-core-edap",
                    "attempt_id": att_id,
                    "artifact_path": "routed.odb",
                    "artifact_sha256": odb_sha,
                    "artifact_bytes": len(odb_bytes),
                    "clock_period_ps": 1500,
                }
            ),
            encoding="utf-8",
        )

    sub_records: dict[str, dict[str, Any]] = {}
    upload_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal upload_count
        if request.url.path == "/v1/meta":
            return httpx.Response(
                200,
                json={
                    "benchmark_release": "1.5.0",
                    "certified_verifier_digest": _VERIFIER_DIGEST,
                },
            )
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_v15"})
        if request.method == "POST" and request.url.path == "/v1/submissions/init":
            body = json.loads(request.read().decode("utf-8"))
            sid = (
                "sub_"
                + hashlib.sha256(f"{body['task_id']}:{body['attempt_id']}".encode()).hexdigest()[
                    :32
                ]
            )
            sub_records[sid] = body
            return httpx.Response(
                200,
                json={"submission_id": sid, "upload": {"method": "PUT", "url": f"/up/{sid}"}},
            )
        if request.method == "PUT" and request.url.path.startswith("/up/"):
            upload_count += 1
            return httpx.Response(200)
        if request.method == "POST" and request.url.path.endswith("/finalize"):
            sid = request.url.path.split("/")[3]
            body = sub_records[sid]
            ticks = 800 if body["attempt_id"] == "att_k0" else 650
            rcpt_payload = _v15_receipt(
                block_id="cva6-core",
                attempt_id=body["attempt_id"],
                submission_id=sid,
                run_id=body["run_id"],
                artifact_sha256=body["artifact_sha256"],
                artifact_bytes=body["artifact_bytes"],
                clock_period_ps=body["clock_period_ps"],
                score_ticks=ticks,
            )
            signed = _sign(priv, key.key_id, "receipt", rcpt_payload)
            return httpx.Response(
                200,
                json={
                    "submission_id": sid,
                    "task_id": body["task_id"],
                    "attempt_id": body["attempt_id"],
                    "status": "completed",
                    "passed": True,
                    "failed_gate": None,
                    "score_ticks": ticks,
                    "score": ticks / 1000.0,
                    "points": ticks / 10.0,
                    "metrics": rcpt_payload["metrics"],
                    "verifier_digest": _VERIFIER_DIGEST,
                    "receipt": signed,
                },
            )
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)
    out_dir = tmp_path / "out_receipts"
    rc = main(
        [
            "submit",
            str(job),
            "--run-id",
            _RUN_ID,
            "--out-dir",
            str(out_dir),
            "--api-url",
            "http://testserver",
            "--concurrency",
            "2",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["submitted_count"] == 2
    assert out["error_count"] == 0
    assert upload_count == 2

    # Both receipts saved directly inside out_dir (no path traversal) and summarize cleanly!
    saved = sorted(out_dir.glob("*.receipt.json"))
    assert len(saved) == 2
    assert all(p.parent.resolve() == out_dir.resolve() for p in saved)

    summary = summarize_receipts_dir(out_dir, [key], strict=False, pinned=True)
    assert summary["public_count"] == 1
    assert summary["public_attempt_count"] == 2
    assert summary["public"]["present_mean_points"] == 72.5

    # Re-running submit reuses BOTH cached receipts without uploading again!
    rc2 = main(
        [
            "submit",
            str(job),
            "--run-id",
            _RUN_ID,
            "--out-dir",
            str(out_dir),
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc2 == 0
    assert upload_count == 2

    # P1-7 & P2-6: submitting two single-trial dirs sequentially to one --out-dir (including
    # case-only attempt_id differences "A1" vs "a1") keeps BOTH receipts with zero collisions.
    sep_out = tmp_path / "sep_out"
    for dir_name, att_id in (("seq_upper", "A1"), ("seq_lower", "a1")):
        tdir = tmp_path / dir_name
        pdir = tdir / "verifier" / "pending_submission"
        pdir.mkdir(parents=True)
        (pdir / "routed.odb").write_bytes(odb_bytes)
        (pdir / "submission_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": PENDING_SUBMISSION_SCHEMA,
                    "release_version": "1.5.0",
                    "task_id": "cva6-core-edap",
                    "attempt_id": att_id,
                    "artifact_path": "routed.odb",
                    "artifact_sha256": odb_sha,
                    "artifact_bytes": len(odb_bytes),
                    "clock_period_ps": 1500,
                }
            ),
            encoding="utf-8",
        )
        rc_sep = main(
            [
                "submit",
                str(tdir),
                "--run-id",
                _RUN_ID,
                "--out-dir",
                str(sep_out),
                "--api-url",
                "http://testserver",
                "--json",
            ],
            transport=transport,
            upload_transport=transport,
        )
        assert rc_sep == 0
        capsys.readouterr()
    sep_saved = sorted(sep_out.glob("*.receipt.json"))
    assert len(sep_saved) == 2
    assert len({p.name.casefold() for p in sep_saved}) == 2
    assert list(sep_out.glob("*.superseded")) == []

    # P1-8: single-file v1.5 submit without FC_ATTEMPT_ID fails BEFORE upload; with it succeeds.
    single_odb = tmp_path / "single.odb"
    single_odb.write_bytes(odb_bytes)
    monkeypatch.delenv("FC_ATTEMPT_ID", raising=False)
    uploads_before = upload_count
    rc_no_att = main(
        [
            "submit",
            str(single_odb),
            "--task",
            "cva6-core-edap",
            "--clock-period-ps",
            "1500",
            "--release",
            "1.5.0",
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc_no_att == 1
    assert (
        "requires a non-empty attempt_id"
        in json.loads(capsys.readouterr().out)["errors"][0]["error"]
    )
    assert upload_count == uploads_before

    monkeypatch.setenv("FC_ATTEMPT_ID", "env_att_0")
    rc_env_att = main(
        [
            "submit",
            str(single_odb),
            "--task",
            "cva6-core-edap",
            "--clock-period-ps",
            "1500",
            "--release",
            "1.5.0",
            "--out-dir",
            str(tmp_path / "env_out"),
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
        upload_transport=transport,
    )
    assert rc_env_att == 0
    assert upload_count == uploads_before + 1
    capsys.readouterr()


def test_v12_inline_pending_state_resumes_from_host_trial_and_certify_binding(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """P1-9: v1.2 inline state resumes on host submit; P2-3: certify binds run_id & release."""
    priv, key = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")

    trial = tmp_path / "v12_trial"
    pending = trial / "verifier" / "pending_submission"
    pending.mkdir(parents=True)
    odb = b"V12-ODB-DATA"
    odb_sha = "sha256:" + hashlib.sha256(odb).hexdigest()
    (pending / "routed.odb").write_bytes(odb)
    (pending / "submission_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": PENDING_SUBMISSION_SCHEMA,
                "release_version": "1.2.1",
                "task_id": "basilisk-digital-area",
                "artifact_path": "routed.odb",
                "artifact_sha256": odb_sha,
                "artifact_bytes": len(odb),
                "clock_period_ps": None,
            }
        ),
        encoding="utf-8",
    )
    existing_sid = "sub_" + "9" * 32
    (trial / "verifier" / ".basilisk-digital-area.submission_state.json").write_text(
        json.dumps(
            {
                "task_id": "basilisk-digital-area",
                "attempt_id": None,
                "submission_id": existing_sid,
                "run_id": None,
                "artifact_sha256": odb_sha,
                "clock_period_ps": None,
            }
        ),
        encoding="utf-8",
    )

    rcpt_payload = {
        "receipt_version": RECEIPT_VERSION,
        "receipt_id": "rcpt_" + "9" * 32,
        "submission_id": existing_sid,
        "run_id": None,
        "attempt_id": "v12_trial",
        "org_id": "org_v12",
        "model_label": "m",
        "task_id": "basilisk-digital-area",
        "block_id": "basilisk-digital",
        "objective": "area",
        "split": "public",
        "artifact_sha256": odb_sha,
        "artifact_bytes": len(odb),
        "clock_period_ps": None,
        "dedup_hit": False,
        "passed": True,
        "failed_gate": None,
        "score_ticks": 700,
        "score": 0.7,
        "points": 70.0,
        "metrics": {"die_area_um2": 1000.0, "fmax_mhz": 100.0, "power_mw": 1.0},
        "verifier_digest": _VERIFIER_DIGEST,
        "release_version": "1.2.1",
        "issued_at": "2026-12-27T12:00:00Z",
    }
    signed_rcpt = _sign(priv, key.key_id, "receipt", rcpt_payload)
    wrong_run_cert = _sign(
        priv,
        key.key_id,
        "run_certificate",
        _v15_cert_from_receipts(
            [_v15_receipt(block_id="pub-00", attempt_id="att_0", run_id="run_" + "f" * 32)],
            certification_class="self_reported",
            run_id="run_" + "f" * 32,
        ),
    )

    served_release = "1.2.1"
    uploads = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal uploads
        if request.url.path == "/v1/meta":
            return httpx.Response(
                200,
                json={
                    "benchmark_release": served_release,
                    "certified_verifier_digest": _VERIFIER_DIGEST,
                },
            )
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_v12"})
        if request.method == "GET" and request.url.path == f"/v1/submissions/{existing_sid}":
            return httpx.Response(
                200,
                json={
                    "submission_id": existing_sid,
                    "task_id": "basilisk-digital-area",
                    "status": "completed",
                    "passed": True,
                    "failed_gate": None,
                    "score_ticks": 700,
                    "score": 0.7,
                    "points": 70.0,
                    "metrics": rcpt_payload["metrics"],
                    "verifier_digest": _VERIFIER_DIGEST,
                    "receipt": signed_rcpt,
                },
            )
        if request.method == "PUT":
            uploads += 1
            return httpx.Response(200)
        if request.method == "POST" and request.url.path.endswith("/certificate"):
            return httpx.Response(200, json=wrong_run_cert)
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)
    rc = main(
        ["submit", str(trial), "--api-url", "http://testserver", "--json"],
        transport=transport,
        upload_transport=transport,
    )
    assert rc == 0
    assert uploads == 0
    capsys.readouterr()

    # P2-3: run certify rejects certificate belonging to a different run_id.
    served_release = "1.5.0"
    rc_cert = main(
        [
            "run",
            "certify",
            _RUN_ID,
            "--release",
            "1.5.0",
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
    )
    assert rc_cert == 1
    assert "run_id" in json.loads(capsys.readouterr().out)["error"]


def test_run_certify_cross_release_and_malformed_checkout_release(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """P1-A: certifying older v1.2 run on a v1.5 server works; P1-B: bad pd/RELEASE fails closed."""
    priv, key = _make_keypair()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")

    v12_run_id = "run_12121212121212121212121212121212"
    v12_rcpt_sha = sha256_prefixed(b"v12-rcpt")
    v12_cert = _sign(
        priv,
        key.key_id,
        "run_certificate",
        {
            "certificate_version": RUN_CERTIFICATE_VERSION,
            "certificate_id": "cert_12121212121212121212121212121212",
            "run_id": v12_run_id,
            "org_id": "org_v12",
            "org_tier": "community",
            "certification_class": "self_reported",
            "model_label": "m12",
            "split": "public",
            "single_attempt_policy": True,
            "run_created_at": "2026-12-20T00:00:00Z",
            "dedup_hit_count": 0,
            "prior_org_submissions_on_run_tasks": 0,
            "org_run_count": 1,
            "total_attempts": 1,
            "max_attempts_per_task": 1,
            "roster_sha256": sha256_prefixed(b"basilisk-digital-area"),
            "operator_voided_count": 0,
            "task_count": 1,
            "passed_count": 1,
            "mean_score": 0.7,
            "mean_points": 70.0,
            "public_30_mean_score": 0.7,
            "public_30_mean_points": 70.0,
            "per_objective": {
                "area": {
                    "task_count": 1,
                    "passed_count": 1,
                    "mean_score": 0.7,
                    "mean_points": 70.0,
                }
            },
            "receipt_digests": [
                {
                    "task_id": "basilisk-digital-area",
                    "receipt_sha256": v12_rcpt_sha,
                    "passed": True,
                    "score_ticks": 700,
                    "score": 0.7,
                }
            ],
            "private_15_summary": None,
            "verifier_digest": _VERIFIER_DIGEST,
            "release_version": "1.2.1",
            "issued_at": "2026-12-20T01:00:00Z",
        },
    )
    v15_cert = _sign(
        priv,
        key.key_id,
        "run_certificate",
        _v15_cert_from_receipts(
            [_v15_receipt(block_id="pub-00", attempt_id="att_0", run_id=_RUN_ID)],
            certification_class="self_reported",
        ),
    )

    api_calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        api_calls.append(f"{request.method} {request.url.path}")
        if request.url.path == "/v1/meta":
            return httpx.Response(
                200,
                json={"benchmark_release": "1.5.0", "certified_verifier_digest": _VERIFIER_DIGEST},
            )
        if request.url.path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_v12"})
        if request.method == "POST" and request.url.path == f"/v1/runs/{v12_run_id}/certificate":
            return httpx.Response(200, json=v12_cert)
        if request.method == "POST" and request.url.path == f"/v1/runs/{_RUN_ID}/certificate":
            return httpx.Response(200, json=v15_cert)
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(handler)
    monkeypatch.chdir(tmp_path)

    # P1-A: certifying a v1.2 run while /v1/meta serves 1.5.0 works (with or without --release).
    out_v12 = tmp_path / "v12_cert.json"
    rc_v12 = main(
        [
            "run",
            "certify",
            v12_run_id,
            "--release",
            "1.2.1",
            "--out",
            str(out_v12),
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
    )
    assert rc_v12 == 0
    assert out_v12.is_file()
    assert json.loads(capsys.readouterr().out)["payload"]["run_id"] == v12_run_id

    # Explicit --release mismatch against the returned certificate is still rejected.
    rc_mismatch = main(
        [
            "run",
            "certify",
            v12_run_id,
            "--release",
            "1.5.0",
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
    )
    assert rc_mismatch == 1
    assert "disagrees with --release" in json.loads(capsys.readouterr().out)["error"]

    # Certifying a v1.5 run succeeds and writes --out.
    out_v15 = tmp_path / "v15_cert.json"
    rc_v15 = main(
        [
            "run",
            "certify",
            _RUN_ID,
            "--release",
            "1.5.0",
            "--out",
            str(out_v15),
            "--api-url",
            "http://testserver",
            "--json",
        ],
        transport=transport,
    )
    assert rc_v15 == 0
    assert out_v15.is_file()
    capsys.readouterr()

    # P1-B: malformed or unknown pd/RELEASE in checkout fails closed without calling the API.
    bad_repo = tmp_path / "bad_repo"
    (bad_repo / "pd" / "tasks").mkdir(parents=True)
    (bad_repo / "pd" / "index.json").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(bad_repo / "pd")
    for bad_marker in ("1.5.0-rc1", "1.6.0", "1.0.0"):
        (bad_repo / "pd" / "RELEASE").write_text(f"{bad_marker}\n", encoding="utf-8")
        calls_before = len(api_calls)
        rc_bad = main(
            ["run", "create", "--model-label", "m", "--api-url", "http://testserver", "--json"],
            transport=transport,
        )
        assert rc_bad == 1
        assert "unsupported release" in json.loads(capsys.readouterr().out)["error"]
        assert len(api_calls) == calls_before
