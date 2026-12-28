from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from frontierchip.contract import (
    CERTIFICATION_CLASSES,
    COMPAT_PROFILES,
    FAKE_DEV_VERIFIER_DIGEST,
    LEGACY_COMPAT_FLAGS,
    PUBLIC_TASK_COUNTS,
    QUOTA_TIERS,
    RECEIPT_DOMAIN_PREFIX,
    RECEIPT_FAILED_GATES,
    RECEIPT_REQUIRED_FIELDS,
    RECEIPT_VERSION,
    REGRADED_RELEASE,
    RUN_CERTIFICATE_DOMAIN_PREFIX,
    RUN_CERTIFICATE_REQUIRED_FIELDS,
    RUN_CERTIFICATE_VERSION,
    SHA256_PREFIXED_RE,
    minor_version,
    release_spec,
)

DocumentKind = Literal["receipt", "run_certificate"]


class ReceiptVerificationError(ValueError):
    pass


@dataclass(frozen=True)
class VerifyingKeyEntry:
    key_id: str
    public_key_b64: str
    algorithm: str = "Ed25519"
    status: str = "active"
    created_at: str = ""
    expires_at: str | None = None
    revoked_at: str | None = None
    wildcard: bool = False


PINNED_VERIFYING_KEYS: tuple[VerifyingKeyEntry, ...] = (
    VerifyingKeyEntry(
        key_id="fc-ed25519-prod-2026-12",
        public_key_b64="p6wsdLCSN7T/zWuGLZ2sSF+MCu8OFIcNq1CqYXWIVZE=",
        algorithm="Ed25519",
        status="active",
        created_at="2026-12-18T06:32:36Z",
    ),
)


@dataclass(frozen=True)
class VerificationResult:
    kind: DocumentKind
    key_id: str
    key_status: str
    trust_source: str
    pinned: bool
    warning: str | None
    payload_sha256: str
    document_sha256: str
    payload: dict[str, Any]
    signature: dict[str, Any]


def _normalize_value(value: Any) -> Any:
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ReceiptVerificationError("non-finite float in payload")
        return 0.0 if value == 0.0 else value
    if isinstance(value, list):
        return [_normalize_value(item) for item in value]
    if isinstance(value, Mapping):
        return {k: _normalize_value(v) for k, v in value.items()}
    raise ReceiptVerificationError(f"unsupported JSON value type: {type(value).__name__}")


def canonical_json_bytes(payload: Mapping[str, Any]) -> bytes:
    normalized = _normalize_value(payload)
    try:
        rendered = json.dumps(
            normalized,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ReceiptVerificationError(f"payload is not valid canonical JSON: {exc}") from exc
    return rendered.encode("utf-8")


def signing_input_bytes(kind: DocumentKind, payload: Mapping[str, Any]) -> bytes:
    prefix = RECEIPT_DOMAIN_PREFIX if kind == "receipt" else RUN_CERTIFICATE_DOMAIN_PREFIX
    return prefix + canonical_json_bytes(payload)


def sha256_prefixed(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def decode_strict_b64(encoded: Any, *, expected_bytes: int, label: str) -> bytes:
    if not isinstance(encoded, str) or not encoded:
        raise ReceiptVerificationError(f"{label} must be a non-empty base64 string")
    try:
        raw = base64.b64decode(encoded.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error, ValueError) as exc:
        raise ReceiptVerificationError(f"{label} is not valid standard base64") from exc
    if len(raw) != expected_bytes:
        raise ReceiptVerificationError(
            f"{label} decoded to {len(raw)} bytes, expected {expected_bytes}"
        )
    if base64.b64encode(raw).decode("ascii") != encoded:
        raise ReceiptVerificationError(f"{label} is not canonically base64-encoded")
    return raw


def _parse_key_entry(raw: Mapping[str, Any]) -> VerifyingKeyEntry:
    algorithm = raw.get("algorithm", "Ed25519")
    if algorithm != "Ed25519":
        raise ReceiptVerificationError(f"unsupported key algorithm: {algorithm!r}")
    key_id = raw.get("key_id")
    if not isinstance(key_id, str) or not key_id.strip():
        raise ReceiptVerificationError("verifying key entry missing non-empty key_id")
    public_key_b64 = raw.get("public_key_b64")
    decode_strict_b64(public_key_b64, expected_bytes=32, label=f"public_key_b64({key_id})")
    status = raw.get("status", "active")
    if status not in ("active", "retiring", "revoked"):
        raise ReceiptVerificationError(f"unexpected verifying key status for {key_id}: {status!r}")
    created_at = raw.get("created_at", "")
    if not isinstance(created_at, str):
        raise ReceiptVerificationError(f"invalid created_at for {key_id}")
    expires_at = raw.get("expires_at")
    if expires_at is not None and not isinstance(expires_at, str):
        raise ReceiptVerificationError(f"invalid expires_at for {key_id}")
    revoked_at = raw.get("revoked_at")
    if revoked_at is not None and not isinstance(revoked_at, str):
        raise ReceiptVerificationError(f"invalid revoked_at for {key_id}")
    return VerifyingKeyEntry(
        key_id=key_id,
        public_key_b64=public_key_b64,
        algorithm="Ed25519",
        status=status,
        created_at=created_at,
        expires_at=expires_at,
        revoked_at=revoked_at,
    )


def parse_verifying_keys_json(data: Any) -> list[VerifyingKeyEntry]:
    entries: list[Any]
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        if "verifying_keys" in data and isinstance(data["verifying_keys"], list):
            entries = data["verifying_keys"]
        elif "keys" in data and isinstance(data["keys"], list):
            entries = data["keys"]
        elif "key_id" in data and "public_key_b64" in data:
            entries = [data]
        else:
            raise ReceiptVerificationError(
                "JSON keyring must contain 'verifying_keys', 'keys', or a single key object"
            )
    else:
        raise ReceiptVerificationError("expected JSON object or list for verifying keys")
    if not entries:
        raise ReceiptVerificationError("verifying key set is empty")
    parsed: list[VerifyingKeyEntry] = []
    for item in entries:
        if not isinstance(item, dict):
            raise ReceiptVerificationError("verifying key entry must be a JSON object")
        parsed.append(_parse_key_entry(item))
    return parsed


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ReceiptVerificationError(f"duplicate JSON key rejected: {key!r}")
        out[key] = value
    return out


def _reject_nonfinite_constant(token: str) -> Any:
    raise ReceiptVerificationError(f"non-finite JSON constant rejected: {token!r}")


def strict_json_loads(text: str) -> Any:
    try:
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonfinite_constant,
        )
    except json.JSONDecodeError as exc:
        raise ReceiptVerificationError(f"invalid JSON: {exc}") from exc


def _parse_single_key_text(raw_bytes: bytes, label: str) -> list[VerifyingKeyEntry]:
    text = raw_bytes.decode("utf-8").strip()
    if text.startswith("-----BEGIN "):
        try:
            loaded = serialization.load_pem_public_key(raw_bytes)
        except Exception as exc:
            raise ReceiptVerificationError(
                f"failed to parse PEM public key {label}: {exc}"
            ) from exc
        if not isinstance(loaded, Ed25519PublicKey):
            raise ReceiptVerificationError(f"PEM key {label} is not an Ed25519 public key")
        raw_pub = loaded.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return [
            VerifyingKeyEntry(
                key_id="*",
                public_key_b64=base64.b64encode(raw_pub).decode("ascii"),
                wildcard=True,
            )
        ]
    if text.startswith("{") or text.startswith("["):
        parsed = strict_json_loads(text)
        return parse_verifying_keys_json(parsed)
    decode_strict_b64(text, expected_bytes=32, label=label)
    return [VerifyingKeyEntry(key_id="*", public_key_b64=text, wildcard=True)]


def _is_loopback_host(hostname: str | None) -> bool:
    return hostname in ("localhost", "127.0.0.1", "::1")


def load_verifying_keys(
    pubkey: str | Path | None = None,
    *,
    allow_insecure_http: bool = False,
    transport: httpx.BaseTransport | None = None,
    timeout_sec: float = 15.0,
) -> tuple[list[VerifyingKeyEntry], str, bool]:
    if pubkey is None:
        if not PINNED_VERIFYING_KEYS:
            raise ReceiptVerificationError(
                "no pinned verifying keys configured; pass --pubkey <path-or-meta-url>"
            )
        return list(PINNED_VERIFYING_KEYS), "pinned", True

    raw_ref = str(pubkey)
    parsed_url = urlparse(raw_ref)
    if parsed_url.scheme in ("http", "https"):
        if (
            parsed_url.scheme == "http"
            and not allow_insecure_http
            and not _is_loopback_host(parsed_url.hostname)
        ):
            raise ReceiptVerificationError(
                "refusing insecure http:// public key URL; use https:// or a local --pubkey file"
            )
        try:
            with httpx.Client(transport=transport, timeout=timeout_sec) as client:
                response = client.get(raw_ref)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ReceiptVerificationError(
                f"failed to fetch verifying keys from {raw_ref}: {exc}"
            ) from exc
        return parse_verifying_keys_json(body), f"url:{raw_ref}", False

    path = Path(raw_ref)
    if path.is_symlink() or not path.is_file():
        raise ReceiptVerificationError(f"verifying key file not found or symlinked: {path}")
    return _parse_single_key_text(path.read_bytes(), str(path)), f"file:{path}", False


def _is_unit_score(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0.0 <= float(value) <= 1.0
    )


def _is_points_score(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0.0 <= float(value) <= 100.0
    )


def _is_positive_finite(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and float(value) > 0.0
    )


def _is_nonneg_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _validate_versioning_invariants(
    payload: Mapping[str, Any], *, is_official: bool = False
) -> None:
    rel_ver = payload.get("release_version")
    bench_rel = payload.get("benchmark_release")
    corpus_ver = payload.get("task_corpus_version")
    judge_ver = payload.get("judge_version")
    compat = payload.get("compat_profile")
    legacy_flags = payload.get("legacy_compat_flags_active")

    if not isinstance(rel_ver, str) or release_spec(rel_ver) is None:
        raise ReceiptVerificationError(f"unsupported or invalid release_version: {rel_ver!r}")
    if bench_rel is not None:
        if not isinstance(bench_rel, str) or not bench_rel.strip():
            raise ReceiptVerificationError(f"invalid benchmark_release: {bench_rel!r}")
        if release_spec(bench_rel) is None:
            raise ReceiptVerificationError(
                f"unsupported or invalid benchmark_release: {bench_rel!r}"
            )
        if minor_version(bench_rel) != minor_version(rel_ver):
            raise ReceiptVerificationError(
                f"benchmark_release {bench_rel!r} minor version disagrees with "
                f"release_version {rel_ver!r}"
            )
    if corpus_ver is not None and not (
        isinstance(corpus_ver, str)
        and corpus_ver.startswith("pd-tasks/")
        and minor_version(corpus_ver.removeprefix("pd-tasks/")) in PUBLIC_TASK_COUNTS
    ):
        raise ReceiptVerificationError(f"invalid task_corpus_version: {corpus_ver!r}")
    if judge_ver is not None and (
        not isinstance(judge_ver, str) or not judge_ver.startswith("judge/")
    ):
        raise ReceiptVerificationError(f"invalid judge_version: {judge_ver!r}")
    if compat is not None and compat not in COMPAT_PROFILES:
        raise ReceiptVerificationError(f"invalid compat_profile: {compat!r}")
    if legacy_flags is not None and (
        not isinstance(legacy_flags, list)
        or not all(isinstance(flag, str) and flag in LEGACY_COMPAT_FLAGS for flag in legacy_flags)
    ):
        raise ReceiptVerificationError(f"invalid legacy_compat_flags_active: {legacy_flags!r}")

    effective_rel = bench_rel if isinstance(bench_rel, str) else rel_ver
    if legacy_flags and (compat == "strict" or effective_rel != REGRADED_RELEASE or is_official):
        raise ReceiptVerificationError(
            f"legacy_compat_flags_active {legacy_flags!r} forbidden under "
            f"compat_profile={compat!r} / benchmark_release={effective_rel!r}"
        )
    if compat == "v1.0-compat":
        if effective_rel != REGRADED_RELEASE:
            raise ReceiptVerificationError(
                f"compat_profile='v1.0-compat' is illegal on benchmark_release={effective_rel!r}"
            )
        if corpus_ver is not None and corpus_ver != "pd-tasks/1.0.0":
            raise ReceiptVerificationError(
                "compat_profile='v1.0-compat' requires task_corpus_version='pd-tasks/1.0.0', "
                f"got {corpus_ver!r}"
            )
    eff_minor = minor_version(effective_rel)
    if eff_minor not in ("1.0", "1.1") and corpus_ver not in (None, f"pd-tasks/{effective_rel}"):
        raise ReceiptVerificationError(
            f"benchmark_release={effective_rel!r} requires "
            f"task_corpus_version='pd-tasks/{effective_rel}', got {corpus_ver!r}"
        )
    if eff_minor == "1.1":
        if effective_rel == "1.1.0":
            if corpus_ver is not None and corpus_ver != "pd-tasks/1.1.0":
                raise ReceiptVerificationError(
                    f"benchmark_release={effective_rel!r} requires "
                    f"task_corpus_version='pd-tasks/1.1.0', got {corpus_ver!r}"
                )
        else:
            allowed_11x = ("pd-tasks/1.1.0", "pd-tasks/1.1.1")
            if corpus_ver is not None and corpus_ver not in allowed_11x:
                raise ReceiptVerificationError(
                    f"benchmark_release={effective_rel!r} requires task_corpus_version in "
                    f"{list(allowed_11x)!r}, got {corpus_ver!r}"
                )


def _validate_receipt_payload(payload: Mapping[str, Any]) -> None:
    missing = sorted(RECEIPT_REQUIRED_FIELDS - payload.keys())
    if missing:
        raise ReceiptVerificationError(
            f"receipt payload missing required fields: {', '.join(missing)}"
        )
    if payload["receipt_version"] != RECEIPT_VERSION:
        raise ReceiptVerificationError(
            f"unexpected receipt_version: {payload['receipt_version']!r}"
        )
    artifact_sha = payload["artifact_sha256"]
    if not isinstance(artifact_sha, str) or not SHA256_PREFIXED_RE.match(artifact_sha):
        raise ReceiptVerificationError(f"invalid artifact_sha256: {artifact_sha!r}")
    vdig = payload["verifier_digest"]
    if not isinstance(vdig, str) or (
        vdig != FAKE_DEV_VERIFIER_DIGEST and not SHA256_PREFIXED_RE.match(vdig)
    ):
        raise ReceiptVerificationError(f"invalid verifier_digest: {vdig!r}")
    _validate_versioning_invariants(payload, is_official=False)
    release = payload.get("benchmark_release") or payload["release_version"]
    spec = release_spec(release)
    assert spec is not None
    if payload["objective"] not in spec.objectives:
        raise ReceiptVerificationError(f"invalid objective: {payload['objective']!r}")
    task_id = payload.get("task_id")
    block_id = payload.get("block_id")
    if (
        not isinstance(task_id, str)
        or not isinstance(block_id, str)
        or not block_id
        or task_id != f"{block_id}-{payload['objective']}"
    ):
        raise ReceiptVerificationError(
            f"receipt task_id {task_id!r} disagrees with block_id={block_id!r} "
            f"and objective={payload['objective']!r}"
        )
    if spec.attempts_per_task > 1:
        attempt_id = payload.get("attempt_id")
        if not isinstance(attempt_id, str) or not attempt_id.strip():
            raise ReceiptVerificationError(
                f"release {release} requires a non-empty attempt_id on receipts"
            )
    if payload["split"] not in ("public", "private"):
        raise ReceiptVerificationError(f"invalid split: {payload['split']!r}")
    artifact_bytes = payload["artifact_bytes"]
    if (
        not isinstance(artifact_bytes, int)
        or isinstance(artifact_bytes, bool)
        or artifact_bytes <= 0
    ):
        raise ReceiptVerificationError(f"invalid artifact_bytes: {artifact_bytes!r}")
    clock_period = payload["clock_period_ps"]
    if clock_period is not None and (
        not isinstance(clock_period, int)
        or isinstance(clock_period, bool)
        or not 1 <= clock_period < 2**63
    ):
        raise ReceiptVerificationError(f"invalid clock_period_ps: {clock_period!r}")
    if not isinstance(payload["dedup_hit"], bool):
        raise ReceiptVerificationError("dedup_hit must be a boolean")
    passed = payload["passed"]
    if not isinstance(passed, bool):
        raise ReceiptVerificationError("passed must be a boolean")
    score_ticks = payload["score_ticks"]
    if (
        not isinstance(score_ticks, int)
        or isinstance(score_ticks, bool)
        or not 0 <= score_ticks <= 1000
    ):
        raise ReceiptVerificationError(
            f"score_ticks must be an integer in [0, 1000]: {score_ticks!r}"
        )
    score = payload["score"]
    if not _is_unit_score(score):
        raise ReceiptVerificationError(f"score must be a finite number in [0.0, 1.0]: {score!r}")
    points = payload["points"]
    if not _is_points_score(points):
        raise ReceiptVerificationError(
            f"points must be a finite number in [0.0, 100.0]: {points!r}"
        )
    if abs(float(score) - (score_ticks / 1000.0)) > 1e-9:
        raise ReceiptVerificationError(
            f"score {score!r} inconsistent with score_ticks {score_ticks}"
        )
    if abs(float(points) - (score_ticks / 10.0)) > 1e-9:
        raise ReceiptVerificationError(
            f"points {points!r} inconsistent with score_ticks {score_ticks}"
        )
    failed_gate = payload["failed_gate"]
    metrics = payload["metrics"]
    if passed:
        if failed_gate is not None:
            raise ReceiptVerificationError("passed receipt must have failed_gate == null")
        if payload["split"] == "public":
            if not isinstance(metrics, dict):
                raise ReceiptVerificationError(
                    "passed public receipt must include public metrics object"
                )
        elif metrics is not None and not isinstance(metrics, dict):
            raise ReceiptVerificationError("private receipt metrics must be null or an object")
        if isinstance(metrics, dict):
            for key in ("die_area_um2", "fmax_mhz"):
                if not _is_positive_finite(metrics.get(key)):
                    raise ReceiptVerificationError(
                        f"invalid public metric {key}: {metrics.get(key)!r}"
                    )
            power_mw = metrics.get("power_mw")
            if power_mw is not None and not _is_positive_finite(power_mw):
                raise ReceiptVerificationError(f"invalid public metric power_mw: {power_mw!r}")
    else:
        if failed_gate not in RECEIPT_FAILED_GATES:
            raise ReceiptVerificationError(
                f"failed receipt has invalid failed_gate: {failed_gate!r}"
            )
        if score_ticks != 0 or float(score) != 0.0 or float(points) != 0.0:
            raise ReceiptVerificationError(
                "failed receipt must have score_ticks == 0 and score == 0.0"
            )
        if metrics is not None:
            raise ReceiptVerificationError("failed receipt must have metrics == null")


def _validate_best_at_k_pair(
    container: Mapping[str, Any],
    score_key: str,
    pts_key: str,
    mean_val: float,
    *,
    label: str,
    required: bool,
) -> float | None:
    best_val = container.get(score_key)
    best_pts = container.get(pts_key)
    if required and (best_val is None or best_pts is None):
        raise ReceiptVerificationError(f"{label} requires both {score_key} and {pts_key}")
    if (best_val is None) != (best_pts is None):
        raise ReceiptVerificationError(
            f"{label} must include both {score_key} and {pts_key} together"
        )
    if best_val is None:
        return None
    if not _is_unit_score(best_val):
        raise ReceiptVerificationError(f"invalid {label} {score_key}: {best_val!r}")
    if not _is_points_score(best_pts):
        raise ReceiptVerificationError(f"invalid {label} {pts_key}: {best_pts!r}")
    if float(best_val) + 1e-5 < mean_val:
        raise ReceiptVerificationError(f"{label} {score_key} cannot be below mean_score")
    if abs(float(best_pts) - float(best_val) * 100.0) > 0.01:
        raise ReceiptVerificationError(f"{label} {pts_key} inconsistent with {score_key}")
    return float(best_val)


def _validate_run_certificate_payload(payload: Mapping[str, Any]) -> None:
    missing = sorted(RUN_CERTIFICATE_REQUIRED_FIELDS - payload.keys())
    if missing:
        raise ReceiptVerificationError(
            f"run certificate payload missing required fields: {', '.join(missing)}"
        )
    if payload["certificate_version"] != RUN_CERTIFICATE_VERSION:
        raise ReceiptVerificationError(
            f"unexpected certificate_version: {payload['certificate_version']!r}"
        )
    vdig = payload["verifier_digest"]
    is_real_digest = isinstance(vdig, str) and bool(SHA256_PREFIXED_RE.match(vdig))
    is_fake_digest = vdig == FAKE_DEV_VERIFIER_DIGEST
    if not is_real_digest and not is_fake_digest:
        raise ReceiptVerificationError(f"invalid verifier_digest: {vdig!r}")
    if payload["certification_class"] == "official" and is_fake_digest:
        raise ReceiptVerificationError(
            f"official certificate cannot carry dev sentinel verifier_digest: {vdig!r}"
        )
    roster_sha = payload["roster_sha256"]
    if not isinstance(roster_sha, str) or not SHA256_PREFIXED_RE.match(roster_sha):
        raise ReceiptVerificationError(f"invalid roster_sha256: {roster_sha!r}")
    if payload["org_tier"] not in QUOTA_TIERS:
        raise ReceiptVerificationError(f"invalid org_tier: {payload['org_tier']!r}")
    if payload["certification_class"] not in CERTIFICATION_CLASSES:
        raise ReceiptVerificationError(
            f"invalid certification_class: {payload['certification_class']!r}"
        )
    if payload["split"] not in ("public", "all"):
        raise ReceiptVerificationError(f"invalid split: {payload['split']!r}")
    if not isinstance(payload["single_attempt_policy"], bool):
        raise ReceiptVerificationError("single_attempt_policy must be a boolean")
    for int_field in (
        "dedup_hit_count",
        "prior_org_submissions_on_run_tasks",
        "org_run_count",
        "total_attempts",
        "max_attempts_per_task",
        "operator_voided_count",
        "task_count",
        "passed_count",
    ):
        if not _is_nonneg_int(payload[int_field]):
            raise ReceiptVerificationError(f"{int_field} must be a non-negative integer")
    # Certificates before 1.2.0 don't have this field.
    cleared_public = payload.get("cleared_public_attempts", 0)
    if not _is_nonneg_int(cleared_public):
        raise ReceiptVerificationError("cleared_public_attempts must be a non-negative integer")
    cleared_private = payload.get("cleared_private_attempts", 0)
    if not _is_nonneg_int(cleared_private):
        raise ReceiptVerificationError("cleared_private_attempts must be a non-negative integer")
    attempts_per_task_val = payload.get("attempts_per_task")
    if attempts_per_task_val is not None:
        if (
            isinstance(attempts_per_task_val, bool)
            or not isinstance(attempts_per_task_val, int)
            or attempts_per_task_val < 1
        ):
            raise ReceiptVerificationError("attempts_per_task must be a positive integer")
        if payload["single_attempt_policy"] and attempts_per_task_val != 1:
            raise ReceiptVerificationError(
                "single_attempt_policy=true conflicts with attempts_per_task != 1"
            )
    is_official = payload["certification_class"] == "official"
    _validate_versioning_invariants(payload, is_official=is_official)
    release = payload.get("benchmark_release") or payload["release_version"]
    spec = release_spec(release)
    assert spec is not None
    expected_k = spec.attempts_per_task
    allowed_objectives = spec.objectives
    public_count = spec.public_task_count
    private_count = spec.private_task_count
    if is_official and expected_k > 1:
        if attempts_per_task_val != expected_k:
            raise ReceiptVerificationError(
                f"official certificate for {release} requires attempts_per_task={expected_k}, "
                f"got {attempts_per_task_val!r}"
            )
    elif attempts_per_task_val is not None and is_official and attempts_per_task_val != expected_k:
        raise ReceiptVerificationError(
            f"official certificate for {release} requires attempts_per_task={expected_k}, "
            f"got {attempts_per_task_val}"
        )
    task_count = payload["task_count"]
    passed_count = payload["passed_count"]
    total_attempts = payload["total_attempts"]
    max_attempts_per_task = payload["max_attempts_per_task"]
    passed_attempts_val = payload.get("passed_attempts_count")
    if passed_attempts_val is not None and (
        not _is_nonneg_int(passed_attempts_val) or passed_attempts_val > total_attempts
    ):
        raise ReceiptVerificationError(f"invalid passed_attempts_count: {passed_attempts_val!r}")
    if task_count <= 0 or passed_count > task_count:
        raise ReceiptVerificationError(
            f"impossible certificate counts: passed_count={passed_count}, task_count={task_count}"
        )
    if (
        total_attempts < task_count
        or max_attempts_per_task < 1
        or max_attempts_per_task > total_attempts
    ):
        raise ReceiptVerificationError(
            f"impossible certificate attempt counts: total_attempts={total_attempts}, "
            f"max_attempts_per_task={max_attempts_per_task}, task_count={task_count}"
        )
    for score_field in ("mean_score", "public_30_mean_score"):
        if not _is_unit_score(payload[score_field]):
            raise ReceiptVerificationError(
                f"{score_field} must be a finite number in [0.0, 1.0]: {payload[score_field]!r}"
            )
    for points_field in ("mean_points", "public_30_mean_points"):
        if not _is_points_score(payload[points_field]):
            raise ReceiptVerificationError(
                f"{points_field} must be a finite number in [0.0, 100.0]: {payload[points_field]!r}"
            )
    if abs(float(payload["mean_points"]) - float(payload["mean_score"]) * 100.0) > 0.01:
        raise ReceiptVerificationError("certificate mean_points inconsistent with mean_score")
    if (
        abs(
            float(payload["public_30_mean_points"]) - float(payload["public_30_mean_score"]) * 100.0
        )
        > 0.01
    ):
        raise ReceiptVerificationError(
            "certificate public_30_mean_points inconsistent with public_30_mean_score"
        )
    if not isinstance(payload["receipt_digests"], list):
        raise ReceiptVerificationError("receipt_digests must be a list")
    seen_tasks: set[str] = set()
    seen_attempt_keys: set[tuple[str, str]] = set()
    seen_digests: set[str] = set()
    entries_by_task: dict[str, list[dict[str, Any]]] = {}
    for entry in payload["receipt_digests"]:
        if not isinstance(entry, dict):
            raise ReceiptVerificationError("receipt_digests entry must be an object")
        tid = entry.get("task_id")
        if not isinstance(tid, str) or not tid:
            raise ReceiptVerificationError(f"invalid or duplicate task_id in certificate: {tid!r}")
        if "-" not in tid:
            raise ReceiptVerificationError(f"invalid task_id format in certificate: {tid!r}")
        block_part, obj_part = tid.rsplit("-", 1)
        if not block_part or obj_part not in allowed_objectives:
            raise ReceiptVerificationError(
                f"certificate task_id {tid!r} has objective {obj_part!r} not allowed "
                f"for release {release}"
            )
        if expected_k == 1:
            if tid in seen_tasks:
                raise ReceiptVerificationError(
                    f"invalid or duplicate task_id in certificate: {tid!r}"
                )
        else:
            att_id = entry.get("attempt_id")
            if not isinstance(att_id, str) or not att_id.strip():
                raise ReceiptVerificationError(
                    f"certificate receipt entry for {tid!r} requires non-empty attempt_id "
                    f"under release {release}"
                )
            attempt_key = (tid, att_id)
            if attempt_key in seen_attempt_keys:
                raise ReceiptVerificationError(
                    f"duplicate (task_id, attempt_id) in certificate: {attempt_key!r}"
                )
            seen_attempt_keys.add(attempt_key)
        seen_tasks.add(tid)
        digest = entry.get("receipt_sha256")
        if not isinstance(digest, str) or not SHA256_PREFIXED_RE.match(digest):
            raise ReceiptVerificationError(f"invalid receipt_sha256 in certificate: {digest!r}")
        if digest in seen_digests:
            raise ReceiptVerificationError(f"duplicate receipt_sha256 in certificate: {digest!r}")
        seen_digests.add(digest)
        if not isinstance(entry.get("passed"), bool):
            raise ReceiptVerificationError("receipt_digests entry missing boolean passed")
        if not _is_unit_score(entry.get("score")):
            raise ReceiptVerificationError(
                f"invalid receipt score in certificate: {entry.get('score')!r}"
            )
        entry_ticks = entry.get("score_ticks")
        if (
            not isinstance(entry_ticks, int)
            or isinstance(entry_ticks, bool)
            or not 0 <= entry_ticks <= 1000
        ):
            raise ReceiptVerificationError(
                f"invalid receipt score_ticks in certificate: {entry_ticks!r}"
            )
        if abs(float(entry["score"]) - (entry_ticks / 1000.0)) > 1e-9:
            raise ReceiptVerificationError(
                f"certificate receipt entry score inconsistent with score_ticks for {tid}"
            )
        if not entry["passed"] and entry_ticks != 0:
            raise ReceiptVerificationError(
                f"failed certificate receipt entry has nonzero ticks: {tid}"
            )
        task_entries = entries_by_task.setdefault(tid, [])
        task_entries.append(entry)
        if expected_k > 1 and len(task_entries) > expected_k:
            raise ReceiptVerificationError(
                f"task {tid!r} has more than {expected_k} attempts in certificate"
            )

    max_entries_per_task = max((len(v) for v in entries_by_task.values()), default=0)
    if payload["single_attempt_policy"] and max_entries_per_task > 1:
        raise ReceiptVerificationError(
            "single_attempt_policy=true certificate cannot contain multiple attempts per task"
        )
    if total_attempts < len(payload["receipt_digests"]):
        raise ReceiptVerificationError(
            f"certificate total_attempts ({total_attempts}) < receipt_digests count "
            f"({len(payload['receipt_digests'])})"
        )
    if max_entries_per_task > max_attempts_per_task:
        raise ReceiptVerificationError(
            f"certificate max_attempts_per_task ({max_attempts_per_task}) < "
            f"max receipt_digests entries per task ({max_entries_per_task})"
        )

    public_passed = sum(
        1 for entries in entries_by_task.values() if any(e["passed"] for e in entries)
    )
    public_passed_attempts = sum(
        1 for entries in entries_by_task.values() for e in entries if e["passed"]
    )
    public_task_mean_sum = sum(
        sum(e["score_ticks"] for e in entries) / (1000.0 * len(entries))
        for entries in entries_by_task.values()
    )
    public_task_best_sum = sum(
        max(e["score_ticks"] for e in entries) / 1000.0 for entries in entries_by_task.values()
    )
    require_k_metrics = is_official and expected_k > 1
    if require_k_metrics and passed_attempts_val is None:
        raise ReceiptVerificationError(
            f"official certificate for {release} requires passed_attempts_count"
        )

    top_best = _validate_best_at_k_pair(
        payload,
        "best_at_k_score",
        "best_at_k_points",
        float(payload["mean_score"]),
        label="certificate",
        required=require_k_metrics,
    )
    pub_best = _validate_best_at_k_pair(
        payload,
        "public_30_best_at_k_score",
        "public_30_best_at_k_points",
        float(payload["public_30_mean_score"]),
        label="certificate",
        required=require_k_metrics,
    )
    for pct_key in (
        "pass_at_1_pct",
        "pass_at_k_pct",
        "public_30_pass_at_1_pct",
        "public_30_pass_at_k_pct",
    ):
        pct_val = payload.get(pct_key)
        if require_k_metrics and pct_val is None:
            raise ReceiptVerificationError(f"official certificate for {release} requires {pct_key}")
        if pct_val is not None and not _is_points_score(pct_val):
            raise ReceiptVerificationError(f"invalid certificate {pct_key}: {pct_val!r}")

    top_pass_1 = payload.get("pass_at_1_pct")
    top_pass_k = payload.get("pass_at_k_pct")
    expected_top_pass_k = 100.0 * passed_count / task_count
    if top_pass_k is not None and abs(float(top_pass_k) - expected_top_pass_k) > 0.06:
        raise ReceiptVerificationError(
            f"certificate pass_at_k_pct ({top_pass_k}) disagrees with passed_count/task_count"
        )
    if (
        top_pass_1 is not None
        and top_pass_k is not None
        and float(top_pass_1) > float(top_pass_k) + 0.06
    ):
        raise ReceiptVerificationError("certificate pass_at_1_pct cannot exceed pass_at_k_pct")

    per_obj = payload["per_objective"]
    if not isinstance(per_obj, dict):
        raise ReceiptVerificationError("per_objective must be a mapping")
    obj_tasks_total = 0
    obj_passed_total = 0
    for obj_name, stats in per_obj.items():
        if obj_name not in allowed_objectives or not isinstance(stats, dict):
            raise ReceiptVerificationError(f"invalid per_objective entry: {obj_name!r}")
        if not _is_nonneg_int(stats.get("task_count")) or not _is_nonneg_int(
            stats.get("passed_count")
        ):
            raise ReceiptVerificationError(f"invalid counts in per_objective[{obj_name!r}]")
        if stats["passed_count"] > stats["task_count"]:
            raise ReceiptVerificationError(f"impossible counts in per_objective[{obj_name!r}]")
        if not _is_unit_score(stats.get("mean_score")):
            raise ReceiptVerificationError(f"invalid mean_score in per_objective[{obj_name!r}]")
        if not _is_points_score(stats.get("mean_points")):
            raise ReceiptVerificationError(f"invalid mean_points in per_objective[{obj_name!r}]")
        if abs(float(stats["mean_points"]) - float(stats["mean_score"]) * 100.0) > 0.01:
            raise ReceiptVerificationError(
                f"per_objective[{obj_name!r}] mean_points inconsistent with mean_score"
            )
        obj_label = f"per_objective[{obj_name!r}]"
        obj_att = stats.get("attempt_count")
        if require_k_metrics and obj_att is None:
            raise ReceiptVerificationError(f"{obj_label} requires attempt_count")
        if obj_att is not None and (
            not _is_nonneg_int(obj_att)
            or obj_att < stats["task_count"]
            or obj_att > stats["task_count"] * expected_k
        ):
            raise ReceiptVerificationError(f"invalid attempt_count in {obj_label}")
        obj_pa = stats.get("passed_attempts_count")
        if require_k_metrics and obj_pa is None:
            raise ReceiptVerificationError(f"{obj_label} requires passed_attempts_count")
        if obj_pa is not None:
            obj_cap = obj_att if obj_att is not None else stats["task_count"] * expected_k
            if not _is_nonneg_int(obj_pa) or not (
                stats["passed_count"] <= obj_pa <= min(stats["passed_count"] * expected_k, obj_cap)
            ):
                raise ReceiptVerificationError(f"invalid passed_attempts_count in {obj_label}")
        _validate_best_at_k_pair(
            stats,
            "best_at_k_score",
            "best_at_k_points",
            float(stats["mean_score"]),
            label=obj_label,
            required=require_k_metrics,
        )
        for obj_pct_key in ("pass_at_1_pct", "pass_at_k_pct"):
            obj_pct = stats.get(obj_pct_key)
            if require_k_metrics and obj_pct is None:
                raise ReceiptVerificationError(f"{obj_label} requires {obj_pct_key}")
            if obj_pct is not None and not _is_points_score(obj_pct):
                raise ReceiptVerificationError(f"invalid {obj_pct_key} in {obj_label}")
        if stats["task_count"] > 0 and stats.get("pass_at_k_pct") is not None:
            exp_obj_pk = 100.0 * stats["passed_count"] / stats["task_count"]
            if abs(float(stats["pass_at_k_pct"]) - exp_obj_pk) > 0.06:
                raise ReceiptVerificationError(
                    f"{obj_label} pass_at_k_pct disagrees with passed_count/task_count"
                )
        if (
            stats.get("pass_at_1_pct") is not None
            and stats.get("pass_at_k_pct") is not None
            and float(stats["pass_at_1_pct"]) > float(stats["pass_at_k_pct"]) + 0.06
        ):
            raise ReceiptVerificationError(f"{obj_label} pass_at_1_pct cannot exceed pass_at_k_pct")
        obj_tasks_total += stats["task_count"]
        obj_passed_total += stats["passed_count"]
    if len(per_obj) == 1:
        only_stats = next(iter(per_obj.values()))
        if abs(float(only_stats["mean_score"]) - float(payload["mean_score"])) > 1e-5:
            raise ReceiptVerificationError(
                "single-objective per_objective mean_score disagrees with certificate mean_score"
            )
        if (
            top_best is not None
            and only_stats.get("best_at_k_score") is not None
            and abs(float(only_stats["best_at_k_score"]) - top_best) > 1e-5
        ):
            raise ReceiptVerificationError(
                "single-objective per_objective best_at_k_score disagrees with certificate"
            )
        if (
            passed_attempts_val is not None
            and only_stats.get("passed_attempts_count") is not None
            and only_stats["passed_attempts_count"] != passed_attempts_val
        ):
            raise ReceiptVerificationError(
                "single-objective per_objective passed_attempts_count disagrees with certificate"
            )
        if (
            top_pass_1 is not None
            and only_stats.get("pass_at_1_pct") is not None
            and abs(float(only_stats["pass_at_1_pct"]) - float(top_pass_1)) > 0.06
        ):
            raise ReceiptVerificationError(
                "single-objective per_objective pass_at_1_pct disagrees with certificate"
            )
        if (
            top_pass_k is not None
            and only_stats.get("pass_at_k_pct") is not None
            and abs(float(only_stats["pass_at_k_pct"]) - float(top_pass_k)) > 0.06
        ):
            raise ReceiptVerificationError(
                "single-objective per_objective pass_at_k_pct disagrees with certificate"
            )

    private_summary = payload["private_15_summary"]
    if is_official and payload["operator_voided_count"] != 0:
        raise ReceiptVerificationError(
            "official certificate requires operator_voided_count == 0, "
            f"got {payload['operator_voided_count']}"
        )
    if is_official and expected_k > 1 and payload["single_attempt_policy"]:
        raise ReceiptVerificationError(
            f"official certificate for {release} requires single_attempt_policy=false "
            f"(k={expected_k})"
        )
    pub_pass_1_expected = (
        100.0
        * sum(
            sum(1 for e in entries if e["passed"]) / len(entries)
            for entries in entries_by_task.values()
        )
        / len(seen_tasks)
        if seen_tasks
        else 0.0
    )
    pub_pass_k_expected = 100.0 * public_passed / len(seen_tasks) if seen_tasks else 0.0
    if seen_tasks:
        pub_p1_val = payload.get("public_30_pass_at_1_pct")
        if pub_p1_val is not None and abs(float(pub_p1_val) - pub_pass_1_expected) > 0.06:
            raise ReceiptVerificationError(
                "certificate public_30_pass_at_1_pct disagrees with receipt_digests"
            )
        pub_pk_val = payload.get("public_30_pass_at_k_pct")
        if pub_pk_val is not None and abs(float(pub_pk_val) - pub_pass_k_expected) > 0.06:
            raise ReceiptVerificationError(
                "certificate public_30_pass_at_k_pct disagrees with receipt_digests"
            )

    if payload["split"] == "public":
        if private_summary is not None:
            raise ReceiptVerificationError(
                "public split certificate must have private_15_summary == null"
            )
        if cleared_private != 0:
            raise ReceiptVerificationError(
                "public split certificate must have cleared_private_attempts == 0"
            )
        if is_official and task_count != public_count:
            raise ReceiptVerificationError(
                f"official public certificate for {release} requires exactly {public_count} tasks, "
                f"got {task_count}"
            )
        if len(seen_tasks) != task_count:
            raise ReceiptVerificationError(
                f"certificate receipt_digests unique task count ({len(seen_tasks)}) "
                f"!= task_count ({task_count})"
            )
        if is_official and expected_k > 1:
            incomplete_tasks = sorted(
                tid for tid, entries in entries_by_task.items() if len(entries) != expected_k
            )
            if incomplete_tasks:
                raise ReceiptVerificationError(
                    f"official public certificate for {release} requires {expected_k} attempts "
                    f"per task; incomplete: {', '.join(incomplete_tasks[:5])}"
                )
            expected_total_attempts = public_count * expected_k + cleared_public
            if total_attempts != expected_total_attempts:
                raise ReceiptVerificationError(
                    f"official public certificate for {release} requires total_attempts == "
                    f"{expected_total_attempts} (tasks*k + cleared_public_attempts), "
                    f"got {total_attempts}"
                )
            if max_attempts_per_task > expected_k + cleared_public:
                raise ReceiptVerificationError(
                    f"official public certificate for {release} has impossible "
                    f"max_attempts_per_task={max_attempts_per_task} "
                    f"(max {expected_k + cleared_public})"
                )
        if passed_attempts_val is not None and passed_attempts_val != public_passed_attempts:
            raise ReceiptVerificationError(
                f"certificate passed_attempts_count ({passed_attempts_val}) "
                f"!= receipt pass count ({public_passed_attempts})"
            )
        if payload["operator_voided_count"] == 0:
            expected_roster_sha = sha256_prefixed("\n".join(sorted(seen_tasks)).encode("utf-8"))
            if roster_sha != expected_roster_sha:
                raise ReceiptVerificationError(
                    "certificate roster_sha256 disagrees with receipt_digests task_ids"
                )
        if public_passed != passed_count:
            raise ReceiptVerificationError(
                f"certificate passed_count ({passed_count}) != receipt pass count ({public_passed})"
            )
        expected_mean = public_task_mean_sum / task_count
        if abs(float(payload["mean_score"]) - expected_mean) > 1e-5:
            raise ReceiptVerificationError("certificate mean_score disagrees with receipt_digests")
        if abs(float(payload["public_30_mean_score"]) - expected_mean) > 1e-5:
            raise ReceiptVerificationError(
                "certificate public_30_mean_score disagrees with receipt_digests"
            )
        expected_best = public_task_best_sum / task_count
        if top_best is not None and abs(top_best - expected_best) > 1e-5:
            raise ReceiptVerificationError(
                "certificate best_at_k_score disagrees with receipt_digests"
            )
        if pub_best is not None and abs(pub_best - expected_best) > 1e-5:
            raise ReceiptVerificationError(
                "certificate public_30_best_at_k_score disagrees with receipt_digests"
            )
        if top_pass_1 is not None and abs(float(top_pass_1) - pub_pass_1_expected) > 0.06:
            raise ReceiptVerificationError(
                "certificate pass_at_1_pct disagrees with receipt_digests"
            )
        if len(per_obj) == 1:
            only_att = next(iter(per_obj.values())).get("attempt_count")
            if only_att is not None and only_att != len(payload["receipt_digests"]):
                raise ReceiptVerificationError(
                    "single-objective per_objective attempt_count disagrees with receipt_digests"
                )
        if obj_tasks_total != task_count or obj_passed_total != passed_count:
            raise ReceiptVerificationError(
                "certificate per_objective totals disagree with task_count"
            )
        by_obj_tasks: dict[str, int] = {}
        by_obj_passed: dict[str, int] = {}
        for tid, entries in entries_by_task.items():
            obj_name = tid.rsplit("-", 1)[1]
            by_obj_tasks[obj_name] = by_obj_tasks.get(obj_name, 0) + 1
            if any(e["passed"] for e in entries):
                by_obj_passed[obj_name] = by_obj_passed.get(obj_name, 0) + 1
        for obj_name, stats in per_obj.items():
            if stats["task_count"] != by_obj_tasks.get(obj_name, 0) or stats[
                "passed_count"
            ] != by_obj_passed.get(obj_name, 0):
                raise ReceiptVerificationError(
                    f"certificate per_objective[{obj_name!r}] disagrees with receipt_digests"
                )
    else:
        if not isinstance(private_summary, dict):
            raise ReceiptVerificationError("split='all' certificate requires private_15_summary")
        priv_tasks = private_summary.get("task_count")
        priv_passed = private_summary.get("passed_count")
        if not _is_nonneg_int(priv_tasks) or priv_tasks <= 0 or not _is_nonneg_int(priv_passed):
            raise ReceiptVerificationError("invalid private_15_summary counts")
        if priv_passed > priv_tasks:
            raise ReceiptVerificationError("impossible private_15_summary passed_count")
        priv_attempts = private_summary.get("attempt_count")
        max_priv_attempts = total_attempts - len(payload["receipt_digests"])
        if priv_attempts is not None and (
            not _is_nonneg_int(priv_attempts)
            or priv_attempts < priv_tasks
            or priv_attempts > max_priv_attempts
            or (expected_k > 1 and priv_attempts > priv_tasks * expected_k)
        ):
            raise ReceiptVerificationError("invalid private_15_summary.attempt_count")
        priv_passed_attempts = private_summary.get("passed_attempts_count")
        if require_k_metrics and priv_passed_attempts is None:
            raise ReceiptVerificationError(
                f"official split='all' certificate for {release} requires "
                "private_15_summary.passed_attempts_count"
            )
        if priv_passed_attempts is not None:
            raw_priv_cap = priv_attempts if priv_attempts is not None else max_priv_attempts
            max_priv_passes = min(priv_passed * expected_k, raw_priv_cap)
            if not _is_nonneg_int(priv_passed_attempts) or not (
                priv_passed <= priv_passed_attempts <= max_priv_passes
            ):
                raise ReceiptVerificationError("invalid private_15_summary.passed_attempts_count")
        if not _is_unit_score(private_summary.get("mean_score")) or not _is_points_score(
            private_summary.get("mean_points")
        ):
            raise ReceiptVerificationError("invalid private_15_summary score/points")
        priv_mean = float(private_summary["mean_score"])
        if abs(float(private_summary["mean_points"]) - priv_mean * 100.0) > 0.01:
            raise ReceiptVerificationError(
                "private_15_summary mean_points inconsistent with mean_score"
            )
        if priv_mean * priv_tasks > priv_passed + 1e-4:
            raise ReceiptVerificationError(
                "private_15_summary mean_score impossible for passed_count"
            )
        if (
            priv_passed_attempts is not None
            and priv_attempts == priv_tasks * expected_k
            and priv_mean * priv_tasks * expected_k > priv_passed_attempts + 1e-3
        ):
            raise ReceiptVerificationError(
                "private_15_summary mean_score impossible for passed_attempts_count"
            )
        priv_best = _validate_best_at_k_pair(
            private_summary,
            "best_at_k_score",
            "best_at_k_points",
            priv_mean,
            label="private_15_summary",
            required=require_k_metrics,
        )
        if priv_best is not None:
            if priv_best * priv_tasks > priv_passed + 1e-4:
                raise ReceiptVerificationError(
                    "private_15_summary best_at_k_score impossible for passed_count"
                )
            if priv_best > expected_k * priv_mean + 1e-4:
                raise ReceiptVerificationError(
                    f"private_15_summary best_at_k_score ({priv_best}) exceeds "
                    f"{expected_k}*mean_score ({expected_k * priv_mean:.6f})"
                )
        for priv_pct_key in ("pass_at_1_pct", "pass_at_k_pct"):
            priv_pct = private_summary.get(priv_pct_key)
            if require_k_metrics and priv_pct is None:
                raise ReceiptVerificationError(
                    f"official split='all' certificate for {release} requires "
                    f"private_15_summary.{priv_pct_key}"
                )
            if priv_pct is not None and not _is_points_score(priv_pct):
                raise ReceiptVerificationError(f"invalid private_15_summary.{priv_pct_key}")
        priv_pass_1 = private_summary.get("pass_at_1_pct")
        priv_pass_k = private_summary.get("pass_at_k_pct")
        if priv_pass_k is not None:
            exp_priv_pk = 100.0 * priv_passed / priv_tasks
            if abs(float(priv_pass_k) - exp_priv_pk) > 0.06:
                raise ReceiptVerificationError(
                    "private_15_summary.pass_at_k_pct disagrees with passed_count/task_count"
                )
        if (
            priv_pass_1 is not None
            and priv_pass_k is not None
            and float(priv_pass_1) > float(priv_pass_k) + 0.06
        ):
            raise ReceiptVerificationError(
                "private_15_summary.pass_at_1_pct cannot exceed pass_at_k_pct"
            )
        if (
            priv_pass_1 is not None
            and priv_passed_attempts is not None
            and priv_attempts == priv_tasks * expected_k
        ):
            exp_priv_p1 = 100.0 * priv_passed_attempts / (priv_tasks * expected_k)
            if abs(float(priv_pass_1) - exp_priv_p1) > 0.06:
                raise ReceiptVerificationError(
                    "private_15_summary.pass_at_1_pct disagrees with passed_attempts_count"
                )
        rset = private_summary.get("receipt_set_sha256")
        if not isinstance(rset, str) or not SHA256_PREFIXED_RE.match(rset):
            raise ReceiptVerificationError("invalid private_15_summary.receipt_set_sha256")
        if not seen_tasks:
            raise ReceiptVerificationError("split='all' certificate missing public receipt_digests")
        if is_official and (len(seen_tasks), priv_tasks, task_count) != (
            public_count,
            private_count,
            public_count + private_count,
        ):
            raise ReceiptVerificationError(
                f"official split='all' certificate for {release} requires {public_count} public "
                f"and {private_count} private tasks, got total={task_count}, "
                f"public={len(seen_tasks)}, private={priv_tasks}"
            )
        if is_official and expected_k > 1:
            incomplete_tasks = sorted(
                tid for tid, entries in entries_by_task.items() if len(entries) != expected_k
            )
            if incomplete_tasks:
                raise ReceiptVerificationError(
                    f"official split='all' certificate for {release} requires {expected_k} "
                    f"attempts per public task; incomplete: {', '.join(incomplete_tasks[:5])}"
                )
            expected_priv_attempts = private_count * expected_k
            if priv_attempts != expected_priv_attempts:
                raise ReceiptVerificationError(
                    f"official split='all' certificate for {release} requires "
                    f"private_15_summary.attempt_count == {expected_priv_attempts}, "
                    f"got {priv_attempts!r}"
                )
            expected_total_attempts = (
                (public_count + private_count) * expected_k + cleared_public + cleared_private
            )
            if total_attempts != expected_total_attempts:
                raise ReceiptVerificationError(
                    f"official split='all' certificate for {release} requires total_attempts == "
                    f"{expected_total_attempts}, got {total_attempts}"
                )
            max_allowed = expected_k + max(cleared_public, cleared_private)
            if max_attempts_per_task > max_allowed:
                raise ReceiptVerificationError(
                    f"official split='all' certificate for {release} has impossible "
                    f"max_attempts_per_task={max_attempts_per_task} (max {max_allowed})"
                )
        if passed_attempts_val is not None:
            if priv_passed_attempts is not None:
                if public_passed_attempts + priv_passed_attempts != passed_attempts_val:
                    raise ReceiptVerificationError(
                        f"split='all' certificate passed_attempts_count ({passed_attempts_val}) "
                        "disagrees with public + private_15_summary.passed_attempts_count"
                    )
            else:
                raw_priv_cap = priv_attempts if priv_attempts is not None else max_priv_attempts
                max_priv_passes = min(priv_passed * expected_k, raw_priv_cap)
                if not (
                    public_passed_attempts + priv_passed
                    <= passed_attempts_val
                    <= public_passed_attempts + max_priv_passes
                ):
                    raise ReceiptVerificationError(
                        f"split='all' certificate passed_attempts_count ({passed_attempts_val}) "
                        "inconsistent with public and private pass bounds"
                    )
        if len(seen_tasks) + priv_tasks != task_count:
            raise ReceiptVerificationError(
                "split='all' certificate task_count disagrees with public + private counts"
            )
        if public_passed + priv_passed != passed_count:
            raise ReceiptVerificationError(
                "split='all' certificate passed_count disagrees with public + private counts"
            )
        expected_pub_mean = public_task_mean_sum / len(seen_tasks)
        if abs(float(payload["public_30_mean_score"]) - expected_pub_mean) > 1e-5:
            raise ReceiptVerificationError(
                "split='all' certificate public_30_mean_score disagrees with receipt_digests"
            )
        expected_pub_best = public_task_best_sum / len(seen_tasks)
        if pub_best is not None and abs(pub_best - expected_pub_best) > 1e-5:
            raise ReceiptVerificationError(
                "split='all' certificate public_30_best_at_k_score disagrees with receipt_digests"
            )
        expected_all_mean = (public_task_mean_sum + priv_mean * priv_tasks) / task_count
        if abs(float(payload["mean_score"]) - expected_all_mean) > 5e-6:
            raise ReceiptVerificationError(
                "split='all' certificate mean_score disagrees with public + private aggregates"
            )
        if top_best is not None:
            if priv_best is None:
                raise ReceiptVerificationError(
                    "split='all' certificate best_at_k_score requires "
                    "private_15_summary.best_at_k_score"
                )
            expected_all_best = (public_task_best_sum + priv_best * priv_tasks) / task_count
            if abs(top_best - expected_all_best) > 5e-6:
                raise ReceiptVerificationError(
                    "split='all' certificate best_at_k_score disagrees with "
                    "public + private aggregates"
                )
        if top_pass_1 is not None:
            if priv_pass_1 is not None:
                exp_all_p1 = (
                    pub_pass_1_expected * len(seen_tasks) + float(priv_pass_1) * priv_tasks
                ) / task_count
                if abs(float(top_pass_1) - exp_all_p1) > 0.11:
                    raise ReceiptVerificationError(
                        "split='all' certificate pass_at_1_pct disagrees with "
                        "public + private aggregates"
                    )
            if (
                passed_attempts_val is not None
                and priv_attempts == priv_tasks * expected_k
                and all(len(entries) == expected_k for entries in entries_by_task.values())
            ):
                exact_all_p1 = 100.0 * passed_attempts_val / (task_count * expected_k)
                if abs(float(top_pass_1) - exact_all_p1) > 0.06:
                    raise ReceiptVerificationError(
                        "split='all' certificate pass_at_1_pct disagrees with passed_attempts_count"
                    )
        if len(per_obj) == 1:
            only_att = next(iter(per_obj.values())).get("attempt_count")
            if (
                only_att is not None
                and priv_attempts is not None
                and only_att != len(payload["receipt_digests"]) + priv_attempts
            ):
                raise ReceiptVerificationError(
                    "single-objective per_objective attempt_count disagrees with "
                    "public + private attempt counts"
                )
        if obj_tasks_total != task_count or obj_passed_total != passed_count:
            raise ReceiptVerificationError(
                "split='all' certificate per_objective totals disagree with task_count"
            )


def _parse_iso_utc(raw: Any, label: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ReceiptVerificationError(f"invalid ISO-8601 timestamp for {label}: {raw!r}")
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ReceiptVerificationError(f"invalid ISO-8601 timestamp for {label}: {raw!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _select_key(keys: Sequence[VerifyingKeyEntry], key_id: str) -> VerifyingKeyEntry:
    for entry in keys:
        if entry.key_id == key_id:
            return entry
    wildcards = [entry for entry in keys if entry.wildcard]
    if len(wildcards) == 1:
        return wildcards[0]
    known = ", ".join(sorted({entry.key_id for entry in keys if not entry.wildcard})) or "(none)"
    raise ReceiptVerificationError(f"unknown signing key_id {key_id!r}; available keys: {known}")


def verify_signed_document(
    document: Any,
    keys: Sequence[VerifyingKeyEntry],
    *,
    expected_kind: Literal["receipt", "run_certificate", "any"] = "any",
    trust_source: str = "explicit",
    pinned: bool = False,
) -> VerificationResult:
    if not isinstance(document, dict):
        raise ReceiptVerificationError("signed document must be a JSON object")
    if set(document.keys()) != {"payload", "signature"}:
        raise ReceiptVerificationError(
            "signed document must contain exactly 'payload' and 'signature' keys"
        )
    payload = document["payload"]
    signature = document["signature"]
    if not isinstance(payload, dict):
        raise ReceiptVerificationError("document 'payload' must be a JSON object")
    if not isinstance(signature, dict):
        raise ReceiptVerificationError("document 'signature' must be a JSON object")

    has_receipt = "receipt_version" in payload
    has_cert = "certificate_version" in payload
    if has_receipt == has_cert:
        raise ReceiptVerificationError(
            "ambiguous document: payload must carry exactly one of "
            "'receipt_version' or 'certificate_version'"
        )
    kind: DocumentKind = "receipt" if has_receipt else "run_certificate"
    if expected_kind != "any" and kind != expected_kind:
        raise ReceiptVerificationError(f"expected {expected_kind}, got {kind}")

    if signature.get("algorithm") != "Ed25519":
        raise ReceiptVerificationError(
            f"unsupported signature algorithm: {signature.get('algorithm')!r}"
        )
    key_id = signature.get("key_id")
    if not isinstance(key_id, str) or not key_id.strip():
        raise ReceiptVerificationError("signature missing non-empty key_id")
    sig_bytes = decode_strict_b64(
        signature.get("signature_b64"), expected_bytes=64, label="signature_b64"
    )

    key_entry = _select_key(keys, key_id)
    if key_entry.status == "revoked":
        raise ReceiptVerificationError(
            f"signing key_id {key_id!r} is revoked (revoked_at={key_entry.revoked_at})"
        )
    if key_entry.expires_at is not None:
        expires_dt = _parse_iso_utc(key_entry.expires_at, f"key_expires_at({key_id})")
        issued_dt = _parse_iso_utc(payload.get("issued_at"), "payload.issued_at")
        if issued_dt >= expires_dt:
            raise ReceiptVerificationError(
                f"signing key_id {key_id!r} expired at {key_entry.expires_at} "
                f"(before issued_at={payload.get('issued_at')})"
            )
    pub_bytes = decode_strict_b64(
        key_entry.public_key_b64, expected_bytes=32, label=f"public_key_b64({key_entry.key_id})"
    )

    canonical_payload = canonical_json_bytes(payload)
    signed_bytes = signing_input_bytes(kind, payload)
    try:
        Ed25519PublicKey.from_public_bytes(pub_bytes).verify(sig_bytes, signed_bytes)
    except InvalidSignature as exc:
        raise ReceiptVerificationError(
            f"Ed25519 signature verification failed for key_id={key_id!r}"
        ) from exc

    if kind == "receipt":
        _validate_receipt_payload(payload)
    else:
        _validate_run_certificate_payload(payload)

    warning = None
    if not pinned:
        warning = (
            f"UNPINNED TRUST ANCHOR: verified against explicit override ({trust_source}), "
            "not bundled Standard Machines production keys"
        )
    elif key_entry.status == "retiring":
        warning = f"signing key {key_id} is retiring"

    canonical_doc = canonical_json_bytes(document)
    return VerificationResult(
        kind=kind,
        key_id=key_id,
        key_status=key_entry.status,
        trust_source=trust_source,
        pinned=pinned,
        warning=warning,
        payload_sha256=sha256_prefixed(canonical_payload),
        document_sha256=sha256_prefixed(canonical_doc),
        payload=dict(payload),
        signature=dict(signature),
    )


def verify_submission_receipt(
    submission: Mapping[str, Any],
    keys: Sequence[VerifyingKeyEntry],
    *,
    expected_task_id: str | None = None,
    expected_attempt_id: str | None = None,
    expected_artifact_sha256: str | None = None,
    expected_clock_period_ps: int | None = None,
    expected_run_id: str | None = None,
    expected_release: str | None = None,
    trust_source: str = "server-meta",
    pinned: bool = False,
) -> VerificationResult:
    receipt = submission.get("receipt")
    if not isinstance(receipt, dict):
        raise ReceiptVerificationError("completed submission missing signed receipt")
    verified = verify_signed_document(
        receipt,
        keys,
        expected_kind="receipt",
        trust_source=trust_source,
        pinned=pinned,
    )
    payload = verified.payload
    for field in (
        "submission_id",
        "task_id",
        "passed",
        "failed_gate",
        "score_ticks",
        "score",
        "points",
        "metrics",
        "verifier_digest",
    ):
        if field in submission and submission[field] != payload.get(field):
            raise ReceiptVerificationError(
                f"unsigned submission field {field!r} disagrees with signed receipt payload"
            )
    if expected_task_id is not None and payload.get("task_id") != expected_task_id:
        raise ReceiptVerificationError("signed receipt task_id disagrees with submitted task_id")
    if expected_attempt_id is not None and payload.get("attempt_id") != expected_attempt_id:
        raise ReceiptVerificationError(
            "signed receipt attempt_id disagrees with submitted attempt_id"
        )
    if (
        expected_artifact_sha256 is not None
        and payload.get("artifact_sha256") != expected_artifact_sha256
    ):
        raise ReceiptVerificationError(
            "signed receipt artifact_sha256 disagrees with submitted artifact"
        )
    if (
        expected_clock_period_ps is not None
        and payload.get("clock_period_ps") != expected_clock_period_ps
    ):
        raise ReceiptVerificationError(
            "signed receipt clock_period_ps disagrees with submitted period"
        )
    if expected_run_id is not None and payload.get("run_id") != expected_run_id:
        raise ReceiptVerificationError("signed receipt run_id disagrees with submitted run_id")
    if expected_release is not None:
        exp_minor = minor_version(expected_release)
        if minor_version(payload.get("release_version")) != exp_minor:
            raise ReceiptVerificationError(
                f"signed receipt is for release {payload.get('release_version')!r}, "
                f"not {expected_release!r}"
            )
        bench_rel = payload.get("benchmark_release")
        if bench_rel is not None and minor_version(bench_rel) != exp_minor:
            raise ReceiptVerificationError(
                f"signed receipt benchmark_release is {bench_rel!r}, not {expected_release!r}"
            )
    return verified


def verify_receipt_file(
    path: Path,
    keys: Sequence[VerifyingKeyEntry],
    *,
    expected_kind: Literal["receipt", "run_certificate", "any"] = "any",
    trust_source: str = "explicit",
    pinned: bool = False,
) -> VerificationResult:
    if path.is_symlink():
        raise ReceiptVerificationError(f"refusing symlinked receipt path: {path}")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ReceiptVerificationError(f"cannot read {path}: {exc}") from exc
    try:
        doc = strict_json_loads(raw.decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise ReceiptVerificationError(f"invalid UTF-8 in {path}: {exc}") from exc
    return verify_signed_document(
        doc,
        keys,
        expected_kind=expected_kind,
        trust_source=trust_source,
        pinned=pinned,
    )
