from __future__ import annotations

import re
from dataclasses import dataclass

CONTRACT_VERSION = "fc-hosted-v1"
CONTRACT_REVISION = "2026-12-28.1"
API_PREFIX = "/v1"
CURRENT_RELEASE = "1.2.1"
_HOSTED_API_URL = "https://api.frontierchip.standardmachines.com"
# Names the release that a layout was built for, so that the grader can refuse one it can't grade.
RELEASE_HEADER = "FrontierChip-Release"
REGRADED_RELEASE = "1.0.0-regraded"

RECEIPT_VERSION = "fc-receipt-v1"
RUN_CERTIFICATE_VERSION = "fc-run-cert-v1"
PENDING_SUBMISSION_SCHEMA = "fc-pending-submission-v2"
# Tasks up to 1.1.1 stage a manifest without a release. The 1.1.1 grader handles all of them.
UNVERSIONED_PENDING_SCHEMA = "fc-pending-submission-v1"
UNVERSIONED_PENDING_RELEASE = "1.1.1"

RECEIPT_DOMAIN_PREFIX = b"frontierchip:fc-receipt-v1\n"
RUN_CERTIFICATE_DOMAIN_PREFIX = b"frontierchip:fc-run-cert-v1\n"

OBJECTIVES: tuple[str, ...] = ("area", "edap", "fmax", "power")
EDAP_ONLY_OBJECTIVES: tuple[str, ...] = ("edap",)


@dataclass(frozen=True)
class ReleaseSpec:
    """Release-scoped evaluation contract for a FrontierChip major.minor track."""

    public_task_count: int
    private_task_count: int
    objectives: tuple[str, ...]
    attempts_per_task: int
    api_url: str | None = None

    @property
    def expected_public_attempts(self) -> int:
        return self.public_task_count * self.attempts_per_task

    @property
    def expected_private_attempts(self) -> int:
        return self.private_task_count * self.attempts_per_task


# The hosted API grades with the latest release only. This client works with every patch release of
# these major.minor versions. A release that changes the public tasks, their constraints or their
# references needs a new minor version.
RELEASE_SPECS: dict[str, ReleaseSpec] = {
    "1.0": ReleaseSpec(
        public_task_count=120,
        private_task_count=60,
        objectives=OBJECTIVES,
        attempts_per_task=1,
        api_url=None,
    ),
    "1.1": ReleaseSpec(
        public_task_count=120,
        private_task_count=60,
        objectives=OBJECTIVES,
        attempts_per_task=1,
        api_url=_HOSTED_API_URL,
    ),
    "1.2": ReleaseSpec(
        public_task_count=108,
        private_task_count=60,
        objectives=OBJECTIVES,
        attempts_per_task=1,
        api_url=_HOSTED_API_URL,
    ),
    "1.5": ReleaseSpec(
        public_task_count=30,
        private_task_count=30,
        objectives=EDAP_ONLY_OBJECTIVES,
        attempts_per_task=2,
        api_url=_HOSTED_API_URL,
    ),
}

RELEASE_API_URLS: dict[str, str] = {
    minor: spec.api_url for minor, spec in RELEASE_SPECS.items() if spec.api_url is not None
}

# Public and private tasks in each major.minor version. An official run covers every one of them.
PUBLIC_TASK_COUNTS: dict[str, int] = {
    minor: spec.public_task_count for minor, spec in RELEASE_SPECS.items()
}
PRIVATE_TASK_COUNTS: dict[str, int] = {
    minor: spec.private_task_count for minor, spec in RELEASE_SPECS.items()
}
PRIVATE_TASK_COUNT = 60

RELEASE_OBJECTIVES: dict[str, tuple[str, ...]] = {
    minor: spec.objectives for minor, spec in RELEASE_SPECS.items()
}
RELEASE_ATTEMPTS_PER_TASK: dict[str, int] = {
    minor: spec.attempts_per_task for minor, spec in RELEASE_SPECS.items()
}

QUOTA_TIERS: frozenset[str] = frozenset(
    {"community", "lab-partner", "official-eval", "private-eval"}
)

CERTIFICATION_CLASSES: frozenset[str] = frozenset({"official", "self_reported"})
COMPAT_PROFILES: frozenset[str] = frozenset({"strict", "v1.0-compat"})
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
        # Fixed fc-run-cert-v1 wire key retained across all v1.x releases (like public_30_*):
        # holds the private split aggregate (60 tasks on v1.0-v1.3; 30 tasks / 60 attempts on v1.5).
        "private_15_summary",
        "verifier_digest",
        "release_version",
        "issued_at",
    }
)

SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}\Z")
FAKE_DEV_VERIFIER_DIGEST = "sha256:fake-dev-only"
TASK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,95}$")
_RELEASE_RE = re.compile(r"([0-9]+\.[0-9]+)\.[0-9]+(-regraded)?")
SUBMISSION_ID_RE = re.compile(r"^sub_[0-9a-f]{32}$")
RUN_ID_RE = re.compile(r"^run_[0-9a-f]{32}$")


def minor_version(release: object) -> str | None:
    """Return the major.minor version of a release, or None if it isn't a release name."""
    match = _RELEASE_RE.fullmatch(release) if isinstance(release, str) else None
    return match[1] if match else None


def release_spec(release: object) -> ReleaseSpec | None:
    """Return the ReleaseSpec for ``release``, or None if the release is unknown."""
    minor = minor_version(release)
    return RELEASE_SPECS.get(minor) if minor is not None else None
