"""Tests for FrontierChip v1.5 (EDAP-only, k=2, 30 public + 15 private = 90 episodes)."""

from __future__ import annotations

import base64
import hashlib
import json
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
    pub_mean_sum = sum(
        sum(item["score_ticks"] for item in items) / (1000.0 * len(items))
        for items in by_pub_task.values()
    )
    pub_mean = round(pub_mean_sum / pub_task_count, 6)

    private_summary: dict[str, Any] | None = None
    split = "public"
    if private_receipts:
        split = "all"
        by_priv_task: dict[str, list[dict[str, Any]]] = {}
        for r in private_receipts:
            by_priv_task.setdefault(r["task_id"], []).append(r)
        priv_task_count = len(by_priv_task)
        priv_passed_tasks = sum(
            1 for items in by_priv_task.values() if any(item["passed"] for item in items)
        )
        priv_mean_sum = sum(
            sum(item["score_ticks"] for item in items) / (1000.0 * len(items))
            for items in by_priv_task.values()
        )
        priv_mean = round(priv_mean_sum / priv_task_count, 6)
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
            "mean_score": priv_mean,
            "mean_points": round(priv_mean * 100.0, 2),
            "receipt_set_sha256": priv_set_hash,
        }
        task_count = pub_task_count + priv_task_count
        passed_count = pub_passed_tasks + priv_passed_tasks
        total_attempts = len(public_receipts) + len(private_receipts)
        all_mean = round((pub_mean_sum + priv_mean * priv_task_count) / task_count, 6)
    else:
        task_count = pub_task_count
        passed_count = pub_passed_tasks
        total_attempts = len(public_receipts)
        all_mean = pub_mean

    max_attempts = max(len(items) for items in by_pub_task.values())
    if private_receipts:
        by_priv: dict[str, int] = {}
        for r in private_receipts:
            by_priv[r["task_id"]] = by_priv.get(r["task_id"], 0) + 1
        max_attempts = max(max_attempts, max(by_priv.values()))

    first = public_receipts[0]
    roster_sha = sha256_prefixed("\n".join(sorted(by_pub_task)).encode("utf-8"))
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
        "mean_score": all_mean,
        "mean_points": round(all_mean * 100.0, 2),
        "public_30_mean_score": pub_mean,
        "public_30_mean_points": round(pub_mean * 100.0, 2),
        "per_objective": {
            "edap": {
                "task_count": task_count,
                "passed_count": passed_count,
                "mean_score": all_mean,
                "mean_points": round(all_mean * 100.0, 2),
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
    """Build deterministic 30 public (60 episodes) + optional 15 private (30 episodes) receipts.

    Public split design pattern (30 blocks):
      - blocks 00..09 (10 blocks): both attempts pass with 0.80 and 0.60 (mean=0.70, best=0.80)
      - blocks 10..19 (10 blocks): att_0 fails (0.00), att_1 passes (0.50) (mean=0.25, best=0.50)
      - blocks 20..29 (10 blocks): both attempts fail (0.00, 0.00) (mean=0.00, best=0.00)
    Exact public stats:
      - mean@2 = (10*0.70 + 10*0.25 + 10*0.00) / 30 = 9.5 / 30 = 0.316667 (31.67 pts)
      - best@2 = (10*0.80 + 10*0.50 + 10*0.00) / 30 = 13.0 / 30 = 0.433333 (43.33 pts)
      - pass@1 (unbiased) = (10*1.0 + 10*0.5 + 10*0.0) / 30 = 15 / 30 = 50.0%
      - pass@2 = (10 + 10 + 0) / 30 = 20 / 30 = 66.7%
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
        for idx in range(15):
            bid = f"priv-{idx:02d}"
            # 10 pass both (0.60, 0.40), 5 fail both
            pair = [(True, 600), (True, 400)] if idx < 10 else [(False, 0), (False, 0)]
            for k_idx, (passed, ticks) in enumerate(pair):
                priv.append(
                    _v15_receipt(
                        block_id=bid,
                        split="private",
                        attempt_id=f"att_{k_idx}",
                        passed=passed,
                        score_ticks=ticks,
                    )
                )
    return pub, priv


# ---------------------------------------------------------------------------
# contract.py & crypto.py tests
# ---------------------------------------------------------------------------


def test_v15_contract_constants_and_backward_compatibility() -> None:
    assert PUBLIC_TASK_COUNTS == {"1.0": 120, "1.1": 120, "1.2": 108, "1.5": 30}
    assert PRIVATE_TASK_COUNTS == {"1.0": 60, "1.1": 60, "1.2": 60, "1.5": 15}
    assert RELEASE_OBJECTIVES["1.2"] == ("area", "edap", "fmax", "power")
    assert RELEASE_OBJECTIVES["1.5"] == ("edap",)
    assert RELEASE_ATTEMPTS_PER_TASK["1.2"] == 1
    assert RELEASE_ATTEMPTS_PER_TASK["1.5"] == 2
    assert "1.5" in RELEASE_API_URLS
    assert release_spec("1.5.2") == release_spec("1.5.0")


def test_v15_receipt_validation_edap_only_and_attempt_id() -> None:
    priv, key = _make_keypair()

    # Valid v1.5 EDAP receipt passes.
    ok_doc = _sign(priv, key.key_id, "receipt", _v15_receipt())
    verify_signed_document(ok_doc, [key], expected_kind="receipt")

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

    # 2. Valid official split="all" (30 public x 2 + 15 private x 2 = 45 tasks, 90 episodes).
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
    bad_pol = _v15_cert_from_receipts(pub, single_attempt_policy=True, attempts_per_task=None)
    with pytest.raises(ReceiptVerificationError, match="single_attempt_policy=true"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_pol), [key])

    # Negative 6: non-EDAP objective in per_objective rejected on v1.5.
    bad_obj = json.loads(json.dumps(pub_cert))
    bad_obj["per_objective"] = {"area": bad_obj["per_objective"]["edap"]}
    with pytest.raises(ReceiptVerificationError, match="invalid per_objective entry: 'area'"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_obj), [key])

    # Negative 7: official split="all" with wrong private task count (14 != 15) rejected.
    short_priv = [r for r in priv_rcpts if r["block_id"] != "priv-14"]
    bad_priv_cert = _v15_cert_from_receipts(pub, private_receipts=short_priv)
    with pytest.raises(ReceiptVerificationError, match="requires 30 public and 15 private tasks"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", bad_priv_cert), [key])

    # Negative 8: official split="all" with total_attempts < 90 rejected.
    low_tot = json.loads(json.dumps(all_cert))
    low_tot["total_attempts"] = 75
    with pytest.raises(ReceiptVerificationError, match="requires at least 90 total attempts"):
        verify_signed_document(_sign(priv, key.key_id, "run_certificate", low_tot), [key])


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

    # Table formatting renders EDAP-only k=2 cleanly without KeyError on absent objectives.
    table = format_summary_table(summary)
    assert "COMPLETE (30/30 tasks, 60/60 attempts, k=2)" in table
    assert "Mean@2" in table and "Best@2" in table and "Pass@1" in table and "Pass@2" in table
    assert "edap" in table
    assert "area" not in table and "fmax" not in table and "power" not in table

    # Full 45 designs (60 public + 30 private = 90 episodes) -> combined clustered CI over 45.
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
    assert sum_all["verified_receipt_count"] == 90
    assert sum_all["private_15_summary"]["task_count"] == 15
    assert sum_all["private_15_summary"]["attempt_count"] == 30
    assert sum_all["private_15_summary"]["passed_count"] == 10
    assert sum_all["all"]["task_count"] == 45
    assert sum_all["all"]["attempt_count"] == 90
    assert sum_all["all"]["blocks_covered"] == 45
    assert sum_all["all"]["ci95_informative"] is True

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
