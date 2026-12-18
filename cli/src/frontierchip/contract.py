from __future__ import annotations

import re

CONTRACT_VERSION = "fc-hosted-v1"
CONTRACT_REVISION = "2026-12-14.3"
API_PREFIX = "/v1"
DEFAULT_API_URL = "https://api.frontierchip.standardmachines.com"

RECEIPT_VERSION = "fc-receipt-v1"
RUN_CERTIFICATE_VERSION = "fc-run-cert-v1"
PENDING_SUBMISSION_SCHEMA = "fc-pending-submission-v1"

RECEIPT_DOMAIN_PREFIX = b"frontierchip:fc-receipt-v1\n"
RUN_CERTIFICATE_DOMAIN_PREFIX = b"frontierchip:fc-run-cert-v1\n"

PUBLIC_30_TASK_COUNT = 120
ALL_45_TASK_COUNT = 180

OBJECTIVES: tuple[str, ...] = ("area", "edap", "fmax", "power")

QUOTA_TIERS: frozenset[str] = frozenset(
    {"community", "lab-partner", "official-eval", "private-eval"}
)

CERTIFICATION_CLASSES: frozenset[str] = frozenset({"official", "self_reported"})
COMPAT_PROFILES: frozenset[str] = frozenset({"strict", "v1.0-compat"})
TASK_CORPUS_VERSIONS: frozenset[str] = frozenset({"pd-tasks/1.0.0", "pd-tasks/1.1.0"})
LEGACY_COMPAT_FLAGS: frozenset[str] = frozenset(
    {
        "legacy_v1_run_global_connect",
        "allow_legacy_macro_orientations",
        "allow_legacy_unconstrained_endpoints",
        "allow_legacy_missing_welltaps",
    }
)

FAILED_GATES: frozenset[str] = frozenset(
    {
        "handoff",
        "geometry",
        "extraction",
        "equivalence",
        "timing",
        "workload",
        "ir_drop",
        "infra_error",
    }
)

RECEIPT_FAILED_GATES: frozenset[str] = FAILED_GATES - {"infra_error"}

ALLOWED_ARCHIVE_MEMBERS: frozenset[str] = frozenset(
    {
        "routed.odb",
        "routed.def",
        "routed.v",
        "period_ps",
        "clock_period_ps.txt",
        "handoff.json",
        "collected.json",
    }
)

MAX_UNCOMPRESSED_BYTES_CAP = 4_294_967_296

SUBMISSION_STATUSES: frozenset[str] = frozenset(
    {
        "pending_upload",
        "queued",
        "running",
        "completed",
        "failed",
    }
)

SUBMISSION_TERMINAL_STATUSES: frozenset[str] = frozenset({"completed", "failed"})

RECEIPT_REQUIRED_FIELDS: frozenset[str] = frozenset(
    {
        "receipt_version",
        "receipt_id",
        "submission_id",
        "run_id",
        "attempt_id",
        "org_id",
        "model_label",
        "task_id",
        "block_id",
        "objective",
        "split",
        "artifact_sha256",
        "artifact_bytes",
        "clock_period_ps",
        "dedup_hit",
        "passed",
        "failed_gate",
        "score_ticks",
        "score",
        "points",
        "metrics",
        "verifier_digest",
        "release_version",
        "issued_at",
    }
)

RUN_CERTIFICATE_REQUIRED_FIELDS: frozenset[str] = frozenset(
    {
        "certificate_version",
        "certificate_id",
        "run_id",
        "org_id",
        "org_tier",
        "certification_class",
        "model_label",
        "split",
        "single_attempt_policy",
        "run_created_at",
        "dedup_hit_count",
        "prior_org_submissions_on_run_tasks",
        "org_run_count",
        "total_attempts",
        "max_attempts_per_task",
        "roster_sha256",
        "operator_voided_count",
        "task_count",
        "passed_count",
        "mean_score",
        "mean_points",
        "public_30_mean_score",
        "public_30_mean_points",
        "per_objective",
        "receipt_digests",
        "private_15_summary",
        "verifier_digest",
        "release_version",
        "issued_at",
    }
)

SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
FAKE_DEV_VERIFIER_DIGEST = "sha256:fake-dev-only"
TASK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,95}$")
SUBMISSION_ID_RE = re.compile(r"^sub_[0-9a-f]{32}$")
RUN_ID_RE = re.compile(r"^run_[0-9a-f]{32}$")
