from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import re
import tarfile
import tempfile
import zlib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from frontierchip.contract import (
    ALLOWED_ARCHIVE_MEMBERS,
    MAX_UNCOMPRESSED_BYTES_CAP,
    PENDING_SUBMISSION_SCHEMA,
    RELEASE_API_URLS,
    SHA256_PREFIXED_RE,
    UNVERSIONED_PENDING_RELEASE,
    UNVERSIONED_PENDING_SCHEMA,
    minor_version,
    release_spec,
)

HASH_CHUNK_BYTES = 1 << 20
_PRUNED_DISCOVERY_DIRS = frozenset({"agent", "user-agent", "artifacts", "verifier", ".git"})
_MAX_TAR_MEMBERS = 16
_PERIOD_RE = re.compile(r"^[1-9][0-9]{0,18}$")
_SAFE_TOKEN_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_filename_token(raw: str) -> str:
    """Return a single-segment filename token that cannot traverse or collide case-insensitively."""
    cleaned = _SAFE_TOKEN_RE.sub("_", raw).strip(".")
    if not cleaned or cleaned != raw or cleaned.lower() != raw or len(cleaned) > 64:
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
        prefix = cleaned[:48] or "attempt"
        return f"{prefix}_{digest}"
    return cleaned


def _env_attempt_id() -> str | None:
    raw = os.environ.get("FC_ATTEMPT_ID")
    if raw is None:
        return None
    cleaned = raw.strip()
    return cleaned or None


def _is_multi_attempt_release(release: str | None) -> bool:
    spec = release_spec(release)
    return spec is not None and spec.attempts_per_task > 1


def _assign_out_dir_receipt_path(
    out_dir: Path,
    *,
    task_id: str,
    attempt_id: str | None,
    multi_attempt: bool,
    trial_dir: Path | None = None,
    fallback_idx: int = 0,
    used_folded: set[str] | None = None,
) -> Path:
    if not multi_attempt:
        path = out_dir / f"{task_id}.receipt.json"
        if used_folded is not None:
            used_folded.add(str(path).casefold())
        return path
    raw_key = attempt_id or (trial_dir.name if trial_dir is not None else f"attempt_{fallback_idx}")
    token = _safe_filename_token(raw_key)
    candidate_path = out_dir / f"{task_id}.{token}.receipt.json"
    if used_folded is not None and str(candidate_path).casefold() in used_folded:
        suffix = hashlib.sha256(f"{raw_key}:{fallback_idx}".encode()).hexdigest()[:12]
        candidate_path = out_dir / f"{task_id}.{token}_{suffix}.receipt.json"
    if used_folded is not None:
        used_folded.add(str(candidate_path).casefold())
    return candidate_path


class ArtifactDiscoveryError(ValueError):
    pass


class NoSubmissionError(ArtifactDiscoveryError):
    """Raised when a Harbor trial cleanly recorded NO_SUBMISSION (expected 0.0)."""

    def __init__(self, *, task_id: str, trial_dir: Path, detail: str) -> None:
        super().__init__(detail)
        self.task_id = task_id
        self.trial_dir = trial_dir
        self.detail = detail


@dataclass(frozen=True)
class SkippedTrial:
    task_id: str
    trial_dir: Path
    reason: Literal["no_submission"]
    detail: str
    score: float = 0.0


@dataclass(frozen=True)
class DiscoveryFailure:
    task_id: str
    trial_dir: Path
    error: str


@dataclass(frozen=True)
class DiscoveryBatch:
    candidates: list[SubmissionCandidate]
    skipped: list[SkippedTrial]
    errors: list[DiscoveryFailure]


def cleanup_candidates(candidates: Sequence[SubmissionCandidate]) -> None:
    """Remove any repacked temporary archives owned by discovered candidates."""
    for cand in candidates:
        if cand.temp_artifact:
            cand.artifact_path.unlink(missing_ok=True)


@dataclass(frozen=True)
class FileDigest:
    sha256_prefixed: str
    sha256_b64: str
    size_bytes: int


@dataclass
class SubmissionCandidate:
    task_id: str
    artifact_path: Path
    clock_period_ps: int | None
    attempt_id: str | None
    model_label: str | None
    trial_dir: Path | None
    receipt_path: Path
    source_kind: Literal["single_file", "single_dir", "pending_submission", "harbor_trial"]
    harbor_verifier_dir: Path | None = None
    expected_sha256: str | None = None
    expected_bytes: int | None = None
    temp_artifact: bool = False
    # Release named by the task that staged the layout. None when nothing records it.
    release_version: str | None = None


def hash_file_streaming(path: Path, *, chunk_size: int = HASH_CHUNK_BYTES) -> FileDigest:
    if path.is_symlink() or not path.is_file():
        raise ArtifactDiscoveryError(f"artifact must be a regular non-symlink file: {path}")
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_size):
            hasher.update(chunk)
            total += len(chunk)
    if total <= 0:
        raise ArtifactDiscoveryError(f"artifact file is empty: {path}")
    raw = hasher.digest()
    return FileDigest(
        sha256_prefixed="sha256:" + raw.hex(),
        sha256_b64=base64.b64encode(raw).decode("ascii"),
        size_bytes=total,
    )


def parse_positive_int(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise ArtifactDiscoveryError(f"{label} must be a positive integer")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and _PERIOD_RE.match(value.strip()):
        parsed = int(value.strip())
    else:
        raise ArtifactDiscoveryError(f"{label} must be a positive decimal integer: {value!r}")
    if not 1 <= parsed < 2**63:
        raise ArtifactDiscoveryError(f"{label} out of valid range: {parsed}")
    return parsed


def _validate_period_for_task(task_id: str, clock_period_ps: int | None) -> None:
    if task_id.endswith(("-fmax", "-edap")) and clock_period_ps is None:
        raise ArtifactDiscoveryError(
            f"{task_id}: variable-frequency objective requires clock_period_ps"
        )
    if task_id.endswith(("-area", "-power")) and clock_period_ps is not None:
        raise ArtifactDiscoveryError(
            f"{task_id}: fixed-period objective must not specify clock_period_ps "
            f"(got {clock_period_ps})"
        )


def _safe_tar_member_name(raw_name: str, archive_path: Path) -> str:
    if "\x00" in raw_name or raw_name.startswith("/"):
        raise ArtifactDiscoveryError(
            f"disallowed archive member path {raw_name!r} in {archive_path}"
        )
    cleaned = raw_name.removeprefix("./")
    parts = PurePosixPath(cleaned).parts
    if not parts or ".." in parts or len(parts) != 1:
        raise ArtifactDiscoveryError(
            f"disallowed archive member path {raw_name!r} in {archive_path}"
        )
    return parts[0]


def _is_tar_or_gzip_archive(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            head = fh.read(512)
    except OSError:
        return False
    if head[:2] == b"\x1f\x8b":
        return True
    if len(head) >= 265 and head[257:262] == b"ustar":
        return True
    return path.name.endswith((".tar", ".tar.gz", ".tgz"))


def inspect_tar_archive(archive_path: Path) -> tuple[bool, int | None]:
    if not _is_tar_or_gzip_archive(archive_path):
        return False, None
    embedded_period: int | None = None
    has_odb = False
    total_uncompressed = 0
    member_count = 0
    seen_non_period: set[str] = set()
    try:
        with tarfile.open(archive_path, mode="r:*") as tar:
            while (member := tar.next()) is not None:
                member_count += 1
                if member_count > _MAX_TAR_MEMBERS:
                    raise ArtifactDiscoveryError(
                        f"archive exceeds {_MAX_TAR_MEMBERS} member limit: {archive_path}"
                    )
                if not member.isfile() or member.size < 0:
                    raise ArtifactDiscoveryError(
                        f"disallowed non-regular member {member.name!r} in {archive_path}"
                    )
                name = _safe_tar_member_name(member.name, archive_path)
                if name not in ALLOWED_ARCHIVE_MEMBERS:
                    raise ArtifactDiscoveryError(
                        f"disallowed archive member {member.name!r} in {archive_path}"
                    )
                total_uncompressed += member.size
                if total_uncompressed > MAX_UNCOMPRESSED_BYTES_CAP:
                    raise ArtifactDiscoveryError(
                        f"uncompressed archive exceeds 4 GiB limit: {archive_path}"
                    )
                if name in ("period_ps", "clock_period_ps.txt"):
                    if member.size == 0 or member.size > 32:
                        raise ArtifactDiscoveryError(
                            f"invalid {name} size ({member.size}) in {archive_path}"
                        )
                    stream = tar.extractfile(member)
                    if stream is None:
                        raise ArtifactDiscoveryError(f"cannot read {name} in {archive_path}")
                    raw_period = stream.read(33).decode("ascii", errors="strict").strip()
                    parsed = parse_positive_int(raw_period, f"{archive_path}:{name}")
                    if embedded_period is not None and embedded_period != parsed:
                        raise ArtifactDiscoveryError(
                            f"conflicting period members in {archive_path}: "
                            f"{embedded_period} vs {parsed}"
                        )
                    embedded_period = parsed
                else:
                    if name in seen_non_period:
                        raise ArtifactDiscoveryError(
                            f"duplicate archive member {name!r} in {archive_path}"
                        )
                    seen_non_period.add(name)
                    if name == "routed.odb":
                        if member.size <= 0:
                            raise ArtifactDiscoveryError(
                                f"empty routed.odb member in {archive_path}"
                            )
                        has_odb = True
    except (tarfile.TarError, zlib.error, UnicodeError, OSError) as exc:
        raise ArtifactDiscoveryError(f"invalid archive {archive_path}: {exc}") from exc

    if not has_odb:
        raise ArtifactDiscoveryError(
            f"archive {archive_path} is missing canonical routed.odb "
            "(DEF/Verilog-only archives are not supported)"
        )
    return True, embedded_period


def extract_ustar_checkpoint_period(archive_path: Path) -> int | None:
    is_archive, embedded_period = inspect_tar_archive(archive_path)
    return embedded_period if is_archive else None


def _read_period_file(directory: Path) -> int | None:
    for name in ("clock_period_ps.txt", "clock_period_ps", "period_ps"):
        candidate = directory / name
        if candidate.is_file() and not candidate.is_symlink():
            text = candidate.read_text(encoding="utf-8").strip()
            if text:
                return parse_positive_int(text, str(candidate))
    return None


def _read_json_file(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ArtifactDiscoveryError(f"expected regular JSON file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ArtifactDiscoveryError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ArtifactDiscoveryError(f"expected JSON object in {path}")
    return data


def _extract_task_id_from_record(doc: dict[str, Any]) -> str | None:
    for key in ("task_id", "task_name", "task"):
        val = doc.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip().removeprefix("standardmachines/")
        if isinstance(val, dict):
            if isinstance(val.get("name"), str) and val["name"].strip():
                return val["name"].strip().removeprefix("standardmachines/")
            if isinstance(val.get("path"), str) and val["path"].strip():
                return Path(val["path"].strip()).name
    return None


def _extract_attempt_and_model(docs: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    attempt_id: str | None = None
    model_label: str | None = None
    for doc in docs:
        if attempt_id is None:
            for key in ("attempt_id", "id", "trial_id"):
                val = doc.get(key)
                if isinstance(val, str) and val.strip():
                    attempt_id = val.strip()
                    break
        if model_label is None:
            if isinstance(doc.get("model_label"), str) and doc["model_label"].strip():
                model_label = doc["model_label"].strip()
            else:
                cfg = doc.get("config")
                if isinstance(cfg, dict):
                    agent = cfg.get("agent")
                    if isinstance(agent, dict) and isinstance(agent.get("model_name"), str):
                        model_label = agent["model_name"].strip() or None
    return attempt_id, model_label


def _safe_child_path(base: Path, rel: str) -> Path:
    rel_path = Path(rel)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        raise ArtifactDiscoveryError(f"unsafe relative artifact_path in manifest: {rel!r}")
    resolved_base = base.resolve()
    candidate = (resolved_base / rel_path).resolve()
    try:
        candidate.relative_to(resolved_base)
    except ValueError as exc:
        raise ArtifactDiscoveryError(f"artifact_path escapes manifest directory: {rel!r}") from exc
    if (base / rel_path).is_symlink() or not candidate.is_file():
        raise ArtifactDiscoveryError(f"manifest artifact_path missing or symlinked: {candidate}")
    return candidate


def _candidate_from_pending_dir(
    pending_dir: Path,
    *,
    trial_dir: Path | None,
    override_task_id: str | None,
    override_clock: int | None,
    override_attempt: str | None,
    override_model: str | None,
    out_dir: Path | None,
    release: str | None = None,
) -> SubmissionCandidate:
    manifest_path = pending_dir / "submission_manifest.json"
    manifest = _read_json_file(manifest_path)
    schema = manifest.get("schema_version")
    if schema == UNVERSIONED_PENDING_SCHEMA:
        release_version = UNVERSIONED_PENDING_RELEASE
    elif schema == PENDING_SUBMISSION_SCHEMA:
        release_version = manifest.get("release_version")
        if minor_version(release_version) not in RELEASE_API_URLS:
            raise ArtifactDiscoveryError(
                f"unknown release_version {release_version!r} in {manifest_path}; "
                "upgrade the frontierchip CLI"
            )
    else:
        raise ArtifactDiscoveryError(
            f"unsupported pending submission schema_version {schema!r} in {manifest_path}"
        )
    task_id = override_task_id or manifest.get("task_id")
    if not isinstance(task_id, str) or not task_id.strip():
        raise ArtifactDiscoveryError(f"missing task_id in {manifest_path}")
    task_id = task_id.strip()

    rel_artifact = manifest.get("artifact_path")
    if not isinstance(rel_artifact, str) or not rel_artifact.strip():
        raise ArtifactDiscoveryError(f"missing artifact_path in {manifest_path}")
    artifact_path = _safe_child_path(pending_dir, rel_artifact)

    expected_sha256 = manifest.get("artifact_sha256")
    if not isinstance(expected_sha256, str) or not SHA256_PREFIXED_RE.match(expected_sha256):
        raise ArtifactDiscoveryError(f"invalid artifact_sha256 in {manifest_path}")
    expected_bytes = manifest.get("artifact_bytes")
    if (
        not isinstance(expected_bytes, int)
        or isinstance(expected_bytes, bool)
        or expected_bytes <= 0
    ):
        raise ArtifactDiscoveryError(f"invalid artifact_bytes in {manifest_path}")

    raw_clock = manifest.get("clock_period_ps")
    manifest_clock = (
        parse_positive_int(raw_clock, "manifest clock_period_ps") if raw_clock is not None else None
    )
    _, archive_clock = inspect_tar_archive(artifact_path)
    if manifest_clock is not None and archive_clock is not None and manifest_clock != archive_clock:
        raise ArtifactDiscoveryError(
            f"manifest clock_period_ps ({manifest_clock}) conflicts with archive period "
            f"({archive_clock}) in {artifact_path}"
        )
    effective_manifest_clock = manifest_clock if manifest_clock is not None else archive_clock
    if (
        override_clock is not None
        and effective_manifest_clock is not None
        and override_clock != effective_manifest_clock
    ):
        raise ArtifactDiscoveryError(
            f"--clock-period-ps ({override_clock}) conflicts with manifest/archive clock_period_ps "
            f"({effective_manifest_clock}) in {manifest_path}"
        )
    clock_period_ps = override_clock if override_clock is not None else effective_manifest_clock
    _validate_period_for_task(task_id, clock_period_ps)
    attempt_id = (
        override_attempt
        or (
            manifest.get("attempt_id").strip()
            if isinstance(manifest.get("attempt_id"), str) and manifest.get("attempt_id").strip()
            else None
        )
        or (_env_attempt_id() if trial_dir is None else None)
    )
    model_label = override_model
    if trial_dir is not None and (attempt_id is None or model_label is None):
        meta_docs = [
            _read_json_file(trial_dir / name)
            for name in ("result.json", "config.json")
            if (trial_dir / name).is_file() and not (trial_dir / name).is_symlink()
        ]
        found_attempt, found_model = _extract_attempt_and_model(meta_docs)
        attempt_id = attempt_id or found_attempt or trial_dir.name
        model_label = model_label or found_model

    multi_attempt = _is_multi_attempt_release(release_version) or _is_multi_attempt_release(release)
    if out_dir is not None:
        receipt_path = _assign_out_dir_receipt_path(
            out_dir,
            task_id=task_id,
            attempt_id=attempt_id,
            multi_attempt=multi_attempt,
            trial_dir=trial_dir,
        )
    elif trial_dir is not None:
        receipt_path = trial_dir / "verifier" / "receipt.json"
    else:
        receipt_path = pending_dir.parent / "receipt.json"

    harbor_verifier_dir: Path | None = None
    if trial_dir is not None:
        harbor_verifier_dir = trial_dir / "verifier"
    elif pending_dir.name == "pending_submission":
        harbor_verifier_dir = pending_dir.parent

    return SubmissionCandidate(
        task_id=task_id,
        artifact_path=artifact_path,
        clock_period_ps=clock_period_ps,
        attempt_id=attempt_id,
        model_label=model_label,
        trial_dir=trial_dir,
        receipt_path=receipt_path,
        source_kind="pending_submission",
        harbor_verifier_dir=harbor_verifier_dir,
        expected_sha256=expected_sha256,
        expected_bytes=expected_bytes,
        release_version=release_version,
    )


def _bundle_layout_dir(layout_dir: Path) -> Path:
    files = [
        name
        for name in ("routed.odb", "routed.def", "routed.v")
        if (layout_dir / name).is_file() and not (layout_dir / name).is_symlink()
    ]
    if not files:
        raise ArtifactDiscoveryError(
            f"no routed.odb, routed.def, or routed.v found in {layout_dir}"
        )
    fd, tmp_name = tempfile.mkstemp(prefix="frontierchip-bundle-", suffix=".tar.gz")
    os.close(fd)
    bundle_path = Path(tmp_name)
    with (
        bundle_path.open("wb") as raw_out,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0, compresslevel=1) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name in sorted(files):
            src = layout_dir / name
            info = tarfile.TarInfo(name=name)
            info.size = src.stat().st_size
            info.mode = 0o644
            info.mtime = 0
            with src.open("rb") as src_stream:
                tar.addfile(info, src_stream)
    return bundle_path


def _repack_harbor_tree_tar(tree_tar: Path) -> tuple[Path, int | None, bool]:
    _, period_ps = inspect_tar_archive(tree_tar)
    if period_ps is None:
        return tree_tar, None, False
    fd, tmp_name = tempfile.mkstemp(prefix="frontierchip-handoff-", suffix=".tar.gz")
    os.close(fd)
    out_path = Path(tmp_name)
    total_uncompressed = 0
    seen_mapped: set[str] = set()
    try:
        with (
            tarfile.open(tree_tar, mode="r:*") as src_tar,
            out_path.open("wb") as raw_out,
            gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0, compresslevel=1) as gz,
            tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as dst_tar,
        ):
            for member in src_tar.getmembers():
                if not member.isfile() or member.size < 0:
                    raise ArtifactDiscoveryError(
                        f"disallowed non-regular member {member.name!r} in {tree_tar}"
                    )
                clean_name = _safe_tar_member_name(member.name, tree_tar)
                total_uncompressed += member.size
                if total_uncompressed > MAX_UNCOMPRESSED_BYTES_CAP:
                    raise ArtifactDiscoveryError(
                        f"uncompressed checkpoint archive exceeds 4 GiB limit: {tree_tar}"
                    )
                mapped_name = "clock_period_ps.txt" if clean_name == "period_ps" else clean_name
                if mapped_name not in ALLOWED_ARCHIVE_MEMBERS:
                    raise ArtifactDiscoveryError(
                        f"disallowed archive member {member.name!r} in {tree_tar}"
                    )
                if mapped_name in seen_mapped:
                    if mapped_name == "clock_period_ps.txt":
                        continue
                    raise ArtifactDiscoveryError(
                        f"duplicate archive member {member.name!r} in {tree_tar}"
                    )
                seen_mapped.add(mapped_name)
                src_stream = src_tar.extractfile(member)
                if src_stream is None:
                    raise ArtifactDiscoveryError(
                        f"cannot read member {member.name!r} in {tree_tar}"
                    )
                info = tarfile.TarInfo(name=mapped_name)
                info.size = member.size
                info.mode = 0o644
                info.mtime = 0
                dst_tar.addfile(info, src_stream)
    except Exception:
        out_path.unlink(missing_ok=True)
        raise
    return out_path, period_ps, True


def _is_no_submission_verdict(verdict_path: Path) -> bool:
    """Return True if fc-verdict.json matches a clean Harbor NO_SUBMISSION (0.0) record."""
    if verdict_path.is_symlink() or not verdict_path.is_file():
        return False
    try:
        doc = _read_json_file(verdict_path)
    except ArtifactDiscoveryError:
        return False
    score = doc.get("score")
    score_ticks = doc.get("score_ticks")
    return (
        doc.get("passed") is False
        and doc.get("failed_gate") == "handoff"
        and isinstance(score_ticks, int)
        and not isinstance(score_ticks, bool)
        and score_ticks == 0
        and isinstance(score, (int, float))
        and not isinstance(score, bool)
        and float(score) == 0.0
        and doc.get("submission_id") is None
        and doc.get("receipt_id") is None
        and doc.get("verifier_digest") is None
    )


def _best_effort_trial_task_id(trial_dir: Path, override_task_id: str | None) -> str:
    if override_task_id:
        return override_task_id
    for path in (
        trial_dir / "verifier" / "pending_submission" / "submission_manifest.json",
        trial_dir / "result.json",
        trial_dir / "config.json",
    ):
        if path.is_file() and not path.is_symlink():
            try:
                doc = _read_json_file(path)
            except ArtifactDiscoveryError:
                continue
            tid = _extract_task_id_from_record(doc)
            if tid:
                return tid
    return trial_dir.name


def _candidate_from_harbor_trial(
    trial_dir: Path,
    *,
    override_task_id: str | None,
    override_clock: int | None,
    override_attempt: str | None,
    override_model: str | None,
    out_dir: Path | None,
    release: str | None = None,
) -> SubmissionCandidate:
    pending_dir = trial_dir / "verifier" / "pending_submission"
    pending_manifest = pending_dir / "submission_manifest.json"
    if pending_manifest.is_symlink() or pending_manifest.exists():
        return _candidate_from_pending_dir(
            pending_dir,
            trial_dir=trial_dir,
            override_task_id=override_task_id,
            override_clock=override_clock,
            override_attempt=override_attempt,
            override_model=override_model,
            out_dir=out_dir,
            release=release,
        )

    docs: list[dict[str, Any]] = []
    for name in ("result.json", "config.json"):
        path = trial_dir / name
        if path.is_symlink():
            raise ArtifactDiscoveryError(f"refusing symlinked trial metadata: {path}")
        if path.is_file():
            docs.append(_read_json_file(path))

    task_id = override_task_id
    if task_id is None:
        for doc in docs:
            task_id = _extract_task_id_from_record(doc)
            if task_id:
                break
    if task_id is None:
        raise ArtifactDiscoveryError(f"unable to determine task_id for Harbor trial: {trial_dir}")

    found_attempt, found_model = _extract_attempt_and_model(docs)
    attempt_id = override_attempt or found_attempt or trial_dir.name
    model_label = override_model or found_model

    handoff_dir = trial_dir / "artifacts" / "handoff"
    tree_tar = handoff_dir / "tree.tar"
    collected_json = handoff_dir / "collected.json"

    if collected_json.is_symlink():
        raise ArtifactDiscoveryError(f"refusing symlinked collected.json: {collected_json}")
    if tree_tar.is_symlink():
        raise ArtifactDiscoveryError(f"refusing symlinked tree.tar: {tree_tar}")

    artifact_path: Path | None = None
    clock_period_ps = override_clock
    expected_sha256: str | None = None
    expected_bytes: int | None = None
    temp_artifact = False

    if collected_json.is_file():
        collected = _read_json_file(collected_json)
        checkpoint = collected.get("checkpoint")
        if checkpoint in ("collection_failed", "invalid"):
            raise ArtifactDiscoveryError(
                f"damaged Harbor handoff sentinel ({checkpoint!r}) in {collected_json}"
            )
        tar_bytes = collected.get("tar_bytes")
        if tar_bytes is not None and (
            isinstance(tar_bytes, bool) or not isinstance(tar_bytes, int) or tar_bytes < 0
        ):
            raise ArtifactDiscoveryError(
                f"invalid collected.json tar_bytes ({tar_bytes!r}) in {collected_json}"
            )
        if tar_bytes == 0:
            if tree_tar.exists() and tree_tar.stat().st_size > 0:
                raise ArtifactDiscoveryError(
                    f"non-empty tree.tar contradicts collected.json tar_bytes=0 in {trial_dir}"
                )
            raise NoSubmissionError(
                task_id=task_id,
                trial_dir=trial_dir,
                detail=f"NO_SUBMISSION (empty Harbor handoff, score=0.0) in {trial_dir}",
            )
        if tree_tar.is_file() and tree_tar.stat().st_size > 0:
            if (
                isinstance(tar_bytes, int)
                and tar_bytes > 0
                and tree_tar.stat().st_size != tar_bytes
            ):
                raise ArtifactDiscoveryError(f"collected.json tar_bytes mismatch for {tree_tar}")
            if isinstance(checkpoint, dict) and isinstance(checkpoint.get("sha256"), str):
                expected_tree_sha = "sha256:" + checkpoint["sha256"]
                actual_tree = hash_file_streaming(tree_tar)
                if actual_tree.sha256_prefixed != expected_tree_sha:
                    raise ArtifactDiscoveryError(f"collected.json sha256 mismatch for {tree_tar}")
            artifact_path, extracted_period, temp_artifact = _repack_harbor_tree_tar(tree_tar)
            if (
                override_clock is not None
                and extracted_period is not None
                and override_clock != extracted_period
            ):
                if temp_artifact:
                    artifact_path.unlink(missing_ok=True)
                raise ArtifactDiscoveryError(
                    f"--clock-period-ps ({override_clock}) conflicts with embedded checkpoint "
                    f"period_ps ({extracted_period}) in {tree_tar}"
                )
            if clock_period_ps is None:
                clock_period_ps = extracted_period
        elif isinstance(tar_bytes, int) and tar_bytes > 0:
            raise ArtifactDiscoveryError(
                f"tree.tar missing or empty while collected.json declares tar_bytes={tar_bytes} "
                f"in {trial_dir}"
            )
        else:
            raise ArtifactDiscoveryError(
                f"collected.json missing valid tar_bytes in {collected_json}"
            )
    elif tree_tar.is_file() and tree_tar.stat().st_size > 0:
        artifact_path, extracted_period, temp_artifact = _repack_harbor_tree_tar(tree_tar)
        if (
            override_clock is not None
            and extracted_period is not None
            and override_clock != extracted_period
        ):
            if temp_artifact:
                artifact_path.unlink(missing_ok=True)
            raise ArtifactDiscoveryError(
                f"--clock-period-ps ({override_clock}) conflicts with embedded checkpoint "
                f"period_ps ({extracted_period}) in {tree_tar}"
            )
        if clock_period_ps is None:
            clock_period_ps = extracted_period
    else:
        for candidate_dir in (handoff_dir, trial_dir):
            odb = candidate_dir / "routed.odb"
            if odb.is_symlink():
                raise ArtifactDiscoveryError(f"refusing symlinked routed.odb: {odb}")
            if odb.is_file():
                artifact_path = odb
                file_period = _read_period_file(candidate_dir)
                if (
                    override_clock is not None
                    and file_period is not None
                    and override_clock != file_period
                ):
                    raise ArtifactDiscoveryError(
                        f"--clock-period-ps ({override_clock}) conflicts with period file "
                        f"({file_period}) in {candidate_dir}"
                    )
                if clock_period_ps is None:
                    clock_period_ps = file_period
                break

    if artifact_path is None:
        if _is_no_submission_verdict(trial_dir / "verifier" / "fc-verdict.json"):
            raise NoSubmissionError(
                task_id=task_id,
                trial_dir=trial_dir,
                detail=f"NO_SUBMISSION (Harbor verifier verdict, score=0.0) in {trial_dir}",
            )
        raise ArtifactDiscoveryError(
            f"no collected handoff archive or routed.odb found in Harbor trial: {trial_dir}"
        )
    try:
        _validate_period_for_task(task_id, clock_period_ps)
    except Exception:
        if temp_artifact:
            artifact_path.unlink(missing_ok=True)
        raise

    receipt_path = (
        _assign_out_dir_receipt_path(
            out_dir,
            task_id=task_id,
            attempt_id=attempt_id,
            multi_attempt=_is_multi_attempt_release(release),
            trial_dir=trial_dir,
        )
        if out_dir is not None
        else trial_dir / "verifier" / "receipt.json"
    )
    return SubmissionCandidate(
        task_id=task_id,
        artifact_path=artifact_path,
        clock_period_ps=clock_period_ps,
        attempt_id=attempt_id,
        model_label=model_label,
        trial_dir=trial_dir,
        receipt_path=receipt_path,
        source_kind="harbor_trial",
        harbor_verifier_dir=trial_dir / "verifier",
        expected_sha256=expected_sha256,
        expected_bytes=expected_bytes,
        temp_artifact=temp_artifact,
    )


def _is_harbor_trial_dir(directory: Path) -> bool:
    pending_manifest = directory / "verifier" / "pending_submission" / "submission_manifest.json"
    if pending_manifest.is_symlink() or pending_manifest.is_file():
        return True
    collected = directory / "artifacts" / "handoff" / "collected.json"
    if collected.is_symlink() or collected.is_file():
        return True
    verdict = directory / "verifier" / "fc-verdict.json"
    if verdict.is_file() and not verdict.is_symlink():
        return True
    for name in ("result.json", "config.json"):
        path = directory / name
        if path.is_file() and not path.is_symlink():
            try:
                doc = _read_json_file(path)
            except ArtifactDiscoveryError:
                continue
            if doc.keys() & {"task", "task_name", "task_id", "trial_name"}:
                return True
    return False


def _walk_harbor_trials(root: Path) -> list[Path]:
    found: list[Path] = []
    for dirname, dirs, _files in os.walk(root):
        current = Path(dirname)
        dirs[:] = sorted(
            d for d in dirs if d not in _PRUNED_DISCOVERY_DIRS and not (current / d).is_symlink()
        )
        if current != root and _is_harbor_trial_dir(current):
            found.append(current)
            dirs.clear()
    return sorted(found)


def find_repo_root(start: Path) -> Path | None:
    """Return the FrontierChip checkout that contains ``start``, if any."""
    for candidate in (start, *start.parents):
        if (candidate / "pd" / "index.json").is_file() and (candidate / "pd" / "tasks").is_dir():
            return candidate
    return None


def discover_submission_batch(
    target: Path,
    *,
    task_id: str | None = None,
    clock_period_ps: int | None = None,
    attempt_id: str | None = None,
    model_label: str | None = None,
    out_dir: Path | None = None,
    release: str | None = None,
) -> DiscoveryBatch:
    """Discover submittable candidates while isolating per-trial skips and discovery errors."""
    if target.is_symlink():
        raise ArtifactDiscoveryError(f"refusing symlinked submission path: {target}")
    if not target.exists():
        raise ArtifactDiscoveryError(f"submission path does not exist: {target}")

    if target.is_file():
        if not task_id:
            raise ArtifactDiscoveryError(
                "--task <task_id> is required when submitting a single file"
            )
        embedded_clock = extract_ustar_checkpoint_period(target)
        if (
            clock_period_ps is not None
            and embedded_clock is not None
            and clock_period_ps != embedded_clock
        ):
            raise ArtifactDiscoveryError(
                f"--clock-period-ps ({clock_period_ps}) conflicts with embedded period_ps "
                f"({embedded_clock}) in {target}"
            )
        detected_clock = clock_period_ps if clock_period_ps is not None else embedded_clock
        _validate_period_for_task(task_id, detected_clock)
        resolved_attempt = attempt_id or _env_attempt_id()
        receipt_path = (
            _assign_out_dir_receipt_path(
                out_dir,
                task_id=task_id,
                attempt_id=resolved_attempt,
                multi_attempt=_is_multi_attempt_release(release),
            )
            if out_dir is not None
            else _assign_out_dir_receipt_path(
                target.parent,
                task_id=task_id,
                attempt_id=resolved_attempt,
                multi_attempt=_is_multi_attempt_release(release),
            )
        )
        return DiscoveryBatch(
            candidates=[
                SubmissionCandidate(
                    task_id=task_id,
                    artifact_path=target,
                    clock_period_ps=detected_clock,
                    attempt_id=resolved_attempt,
                    model_label=model_label,
                    trial_dir=None,
                    receipt_path=receipt_path,
                    source_kind="single_file",
                )
            ],
            skipped=[],
            errors=[],
        )

    if not target.is_dir():
        raise ArtifactDiscoveryError(f"unsupported submission path: {target}")

    pending_manifest = target / "submission_manifest.json"
    if pending_manifest.is_symlink() or pending_manifest.exists():
        return DiscoveryBatch(
            candidates=[
                _candidate_from_pending_dir(
                    target,
                    trial_dir=None,
                    override_task_id=task_id,
                    override_clock=clock_period_ps,
                    override_attempt=attempt_id,
                    override_model=model_label,
                    out_dir=out_dir,
                    release=release,
                )
            ],
            skipped=[],
            errors=[],
        )

    if _is_harbor_trial_dir(target):
        try:
            cand = _candidate_from_harbor_trial(
                target,
                override_task_id=task_id,
                override_clock=clock_period_ps,
                override_attempt=attempt_id,
                override_model=model_label,
                out_dir=out_dir,
                release=release,
            )
            return DiscoveryBatch(candidates=[cand], skipped=[], errors=[])
        except NoSubmissionError as exc:
            return DiscoveryBatch(
                candidates=[],
                skipped=[
                    SkippedTrial(
                        task_id=exc.task_id,
                        trial_dir=exc.trial_dir,
                        reason="no_submission",
                        detail=exc.detail,
                    )
                ],
                errors=[],
            )
        except ArtifactDiscoveryError as exc:
            return DiscoveryBatch(
                candidates=[],
                skipped=[],
                errors=[
                    DiscoveryFailure(
                        task_id=_best_effort_trial_task_id(target, task_id),
                        trial_dir=target,
                        error=str(exc),
                    )
                ],
            )

    trials = _walk_harbor_trials(target)
    if trials:
        if task_id is not None and len(trials) > 1:
            raise ArtifactDiscoveryError(
                "--task cannot be combined with a multi-trial Harbor job directory"
            )
        if attempt_id is not None and len(trials) > 1:
            raise ArtifactDiscoveryError(
                "--attempt-id cannot be combined with a multi-trial Harbor job directory; "
                "each trial must supply its own unique attempt_id"
            )
        candidates: list[SubmissionCandidate] = []
        skipped: list[SkippedTrial] = []
        errors: list[DiscoveryFailure] = []
        seen_attempts: set[Any] = set()
        try:
            for trial in trials:
                try:
                    cand = _candidate_from_harbor_trial(
                        trial,
                        override_task_id=task_id,
                        override_clock=clock_period_ps,
                        override_attempt=attempt_id,
                        override_model=model_label,
                        out_dir=out_dir,
                        release=release,
                    )
                except NoSubmissionError as exc:
                    skipped.append(
                        SkippedTrial(
                            task_id=exc.task_id,
                            trial_dir=exc.trial_dir,
                            reason="no_submission",
                            detail=exc.detail,
                        )
                    )
                    continue
                except ArtifactDiscoveryError as exc:
                    errors.append(
                        DiscoveryFailure(
                            task_id=_best_effort_trial_task_id(trial, task_id),
                            trial_dir=trial,
                            error=str(exc),
                        )
                    )
                    continue

                if cand.attempt_id is not None:
                    cand_multi = _is_multi_attempt_release(
                        cand.release_version
                    ) or _is_multi_attempt_release(release)
                    att_key: Any = (
                        (cand.task_id, cand.attempt_id) if cand_multi else cand.attempt_id
                    )
                    if att_key in seen_attempts:
                        if cand.temp_artifact:
                            cand.artifact_path.unlink(missing_ok=True)
                        errors.append(
                            DiscoveryFailure(
                                task_id=cand.task_id,
                                trial_dir=trial,
                                error=(
                                    f"duplicate attempt_id {cand.attempt_id!r} across Harbor trials"
                                ),
                            )
                        )
                        continue
                    seen_attempts.add(att_key)
                candidates.append(cand)
        except BaseException:
            cleanup_candidates(candidates)
            raise
        if out_dir is not None:
            task_counts: dict[str, int] = {}
            for cand in candidates:
                task_counts[cand.task_id] = task_counts.get(cand.task_id, 0) + 1
            used_folded: set[str] = set()
            for idx, cand in enumerate(candidates):
                needs_attempt_name = (
                    task_counts[cand.task_id] > 1
                    or _is_multi_attempt_release(cand.release_version)
                    or _is_multi_attempt_release(release)
                )
                cand.receipt_path = _assign_out_dir_receipt_path(
                    out_dir,
                    task_id=cand.task_id,
                    attempt_id=cand.attempt_id,
                    multi_attempt=needs_attempt_name,
                    trial_dir=cand.trial_dir,
                    fallback_idx=idx,
                    used_folded=used_folded,
                )
        return DiscoveryBatch(candidates=candidates, skipped=skipped, errors=errors)

    odb = target / "routed.odb"
    if odb.is_symlink():
        raise ArtifactDiscoveryError(f"refusing symlinked routed.odb: {odb}")
    if odb.is_file():
        if not task_id:
            raise ArtifactDiscoveryError(
                "--task <task_id> is required when submitting a layout directory"
            )
        file_clock = _read_period_file(target)
        if clock_period_ps is not None and file_clock is not None and clock_period_ps != file_clock:
            raise ArtifactDiscoveryError(
                f"--clock-period-ps ({clock_period_ps}) conflicts with period file ({file_clock}) "
                f"in {target}"
            )
        detected_clock = clock_period_ps if clock_period_ps is not None else file_clock
        _validate_period_for_task(task_id, detected_clock)
        resolved_attempt = attempt_id or _env_attempt_id()
        receipt_path = _assign_out_dir_receipt_path(
            out_dir if out_dir is not None else target,
            task_id=task_id,
            attempt_id=resolved_attempt,
            multi_attempt=_is_multi_attempt_release(release),
        )
        return DiscoveryBatch(
            candidates=[
                SubmissionCandidate(
                    task_id=task_id,
                    artifact_path=odb,
                    clock_period_ps=detected_clock,
                    attempt_id=resolved_attempt,
                    model_label=model_label,
                    trial_dir=None,
                    receipt_path=receipt_path,
                    source_kind="single_dir",
                    temp_artifact=False,
                )
            ],
            skipped=[],
            errors=[],
        )

    if (target / "routed.def").is_file() or (target / "routed.v").is_file():
        raise ArtifactDiscoveryError(
            f"layout directory {target} is missing canonical routed.odb "
            "(DEF/Verilog-only submissions are not supported)"
        )

    raise ArtifactDiscoveryError(
        f"no Harbor trials, pending_submission manifest, or routed layout found under {target}"
    )


def discover_submissions(
    target: Path,
    *,
    task_id: str | None = None,
    clock_period_ps: int | None = None,
    attempt_id: str | None = None,
    model_label: str | None = None,
    out_dir: Path | None = None,
    release: str | None = None,
) -> list[SubmissionCandidate]:
    batch = discover_submission_batch(
        target,
        task_id=task_id,
        clock_period_ps=clock_period_ps,
        attempt_id=attempt_id,
        model_label=model_label,
        out_dir=out_dir,
        release=release,
    )
    if batch.errors:
        cleanup_candidates(batch.candidates)
        raise ArtifactDiscoveryError(batch.errors[0].error)
    if batch.skipped:
        cleanup_candidates(batch.candidates)
        raise ArtifactDiscoveryError(batch.skipped[0].detail)
    return batch.candidates


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(data, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)


def write_harbor_rewards(reward_dir: Path, submission: dict[str, Any]) -> None:
    passed = bool(submission.get("passed"))
    failed_gate = submission.get("failed_gate")
    is_infra_error = submission.get("status") == "failed" or failed_gate == "infra_error"
    raw_score = submission.get("score")
    receipt = submission.get("receipt")
    is_sealed_private = (
        not is_infra_error
        and raw_score is None
        and submission.get("score_ticks") is None
        and receipt is None
    )
    score: float | None
    if is_infra_error or is_sealed_private:
        score = None
    elif passed and raw_score is not None:
        score = float(raw_score)
    else:
        score = 0.0

    receipt_id = receipt.get("payload", {}).get("receipt_id") if isinstance(receipt, dict) else None

    if score is not None:
        formatted = f"{score:.6f}".rstrip("0").rstrip(".") if score != 0.0 else "0.0"
        if "." not in formatted:
            formatted += ".0"
        write_text_atomic(reward_dir / "reward.txt", formatted + "\n")
        write_json_atomic(reward_dir / "reward.json", {"reward": score})
    else:
        (reward_dir / "reward.txt").unlink(missing_ok=True)
        (reward_dir / "reward.json").unlink(missing_ok=True)

    verdict_doc: dict[str, Any] = {
        "score": score,
        "score_ticks": submission.get("score_ticks"),
        "points": submission.get("points"),
        "passed": passed,
        "failed_gate": failed_gate,
        "submission_id": submission.get("submission_id"),
        "receipt_id": receipt_id,
        "verifier_digest": submission.get("verifier_digest"),
    }
    if is_infra_error and submission.get("under_review") is True:
        verdict_doc["under_review"] = True
    if passed and submission.get("metrics") is not None:
        verdict_doc["metrics"] = submission["metrics"]
    write_json_atomic(reward_dir / "fc-verdict.json", verdict_doc)
    if isinstance(receipt, dict):
        write_receipt(reward_dir / "receipt.json", receipt)
    else:
        # A receipt from an earlier submission must not sit beside a result without one.
        set_receipt_aside(reward_dir / "receipt.json")


def write_receipt(path: Path, receipt: dict[str, Any]) -> None:
    """Save a receipt. Keep a different one that is already there under another name."""
    if _saved_document(path) != receipt:
        set_receipt_aside(path)
    write_json_atomic(path, receipt)


def set_receipt_aside(path: Path) -> None:
    """Rename a saved receipt so that `summarize` no longer reads it."""
    if path.is_file() and not path.is_symlink():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        os.replace(path, path.with_name(f"{path.name}.{digest}.superseded"))


def _saved_document(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def iter_file_chunks(path: Path, *, chunk_size: int = HASH_CHUNK_BYTES) -> Iterator[bytes]:
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            yield chunk
