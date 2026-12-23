#!/usr/bin/env bash
# frontierchip-hosted-stub: fc-hosted-v1
set -euo pipefail

TASK_ID="${FC_TASK_ID:-ultraembedded-jpeg-decoder-power}"
FMAX_PERIOD="0"
MAX_UNCOMPRESSED="4294967296"
MAX_ARCHIVE_BYTES="536870912"
API_URL="${FC_API_URL:-https://api.frontierchip.standardmachines.com}"
HANDOFF_DIR="${FC_HANDOFF_DIR:-/var/lib/handoff}"
VERIFIER_DIR="${FC_VERIFIER_DIR:-/logs/verifier}"
PENDING_DIR="${VERIFIER_DIR}/pending_submission"
mkdir -p "${VERIFIER_DIR}"

if [ -x /usr/bin/python3 ]; then
  PY_BIN=/usr/bin/python3
else
  PY_BIN=python3
fi

stage_handoff() {
  "${PY_BIN}" -I - "${HANDOFF_DIR}" "${PENDING_DIR}" "${VERIFIER_DIR}" \
    "${TASK_ID}" "${FMAX_PERIOD}" "${MAX_UNCOMPRESSED}" "${MAX_ARCHIVE_BYTES}" <<'PY'
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import zlib
from pathlib import Path, PurePosixPath

handoff = Path(sys.argv[1])
pending = Path(sys.argv[2])
verifier_dir = Path(sys.argv[3])
task_id = sys.argv[4]
fmax_period = sys.argv[5] == "1"
max_uncompressed = int(sys.argv[6])
max_archive_bytes = int(sys.argv[7])

ALLOWED = {
    "routed.odb",
    "routed.def",
    "routed.v",
    "clock_period_ps.txt",
    "handoff.json",
    "collected.json",
}
MAX_MEMBERS = 16
CHUNK = 1 << 20
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class InfraError(Exception):
    pass


class PolicyRejection(Exception):
    pass


def write_atomic(path: Path, data: bytes, *, mode: int = 0o644) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        fd = os.open(tmp, flags, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def clear_rewards() -> None:
    for name in ("reward.txt", "reward.json", "fc-verdict.json"):
        target = verifier_dir / name
        if target.exists() or target.is_symlink():
            if target.is_symlink() or not target.is_file():
                raise InfraError(f"refusing to clear non-regular verifier output {name}")
            target.unlink()


def write_status(payload: dict) -> None:
    write_atomic(
        verifier_dir / "fc-status.json",
        (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8"),
    )


def write_zero_verdict() -> None:
    # Harbor 0.28.0 requires flat numeric reward.json; rich verdict lives in fc-verdict.json.
    write_atomic(verifier_dir / "reward.txt", b"0.0\n")
    write_atomic(verifier_dir / "reward.json", b'{"reward":0.0}\n')
    write_atomic(
        verifier_dir / "fc-verdict.json",
        b'{"failed_gate":"handoff","passed":false,"receipt_id":null,"score":0.0,"score_ticks":0,"submission_id":null,"verifier_digest":null}\n',
    )


def fail_infra(reason: str) -> None:
    shutil.rmtree(pending, ignore_errors=True)
    clear_rewards()
    write_status(
        {
            "schema_version": 1,
            "state": "infra_error",
            "task_id": task_id,
            "reason": reason,
        }
    )
    print(f"INFRA_ERROR: {reason}", file=sys.stderr)
    sys.exit(1)


def safe_member_name(raw_name: str) -> str:
    if "\x00" in raw_name or raw_name.startswith("/"):
        raise PolicyRejection(f"disallowed archive path: {raw_name}")
    cleaned = raw_name.removeprefix("./")
    parts = PurePosixPath(cleaned).parts
    if not parts or ".." in parts or len(parts) != 1:
        raise PolicyRejection(f"disallowed archive path: {raw_name}")
    return parts[0]


try:
    clear_rewards()
    period_env = os.environ.get("FC_CLOCK_PERIOD_PS") or None
    period_int = None
    if period_env is not None:
        if not re.fullmatch(r"[1-9][0-9]{0,18}", period_env) or int(period_env) >= 2**63:
            raise InfraError(f"invalid FC_CLOCK_PERIOD_PS: {period_env!r}")
        period_int = int(period_env)

    tree_tar = handoff / "tree.tar"
    collected = handoff / "collected.json"

    # Harbor custody mode: collected.json is mandatory (never convert missing or damaged
    # custody metadata into an unsigned local 0.0, and never accept loose routed.odb).
    if collected.is_symlink() or not collected.is_file():
        raise InfraError("missing or invalid collected.json")
    try:
        cdoc = json.loads(collected.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InfraError(f"unreadable collected.json: {exc}") from exc
    if not isinstance(cdoc, dict) or cdoc.get("schema_version") != 2:
        raise InfraError("collected.json must be a schema_version=2 JSON object")
    ckpt = cdoc.get("checkpoint")
    tar_bytes = cdoc.get("tar_bytes")
    if (
        (isinstance(ckpt, str) and ckpt in ("collection_failed", "invalid"))
        or type(tar_bytes) is not int
        or tar_bytes < 0
    ):
        raise InfraError(f"damaged handoff collection ({ckpt!r})")

    if ckpt is None:
        if tar_bytes != 0:
            raise InfraError("unsubmitted checkpoint has non-zero tar_bytes")
        if tree_tar.is_symlink() or (tree_tar.exists() and tree_tar.stat().st_size > 0):
            raise InfraError("non-empty tree.tar contradicts collected.json tar_bytes=0")
        shutil.rmtree(pending, ignore_errors=True)
        write_zero_verdict()
        write_status(
            {
                "schema_version": 1,
                "state": "no_submission",
                "task_id": task_id,
                "reason": "handoff_no_submission",
            }
        )
        print("NO_SUBMISSION")
        sys.exit(0)

    if (
        not isinstance(ckpt, dict)
        or type(ckpt.get("sequence")) is not int
        or ckpt["sequence"] <= 0
        or not isinstance(ckpt.get("sha256"), str)
        or not _HEX64.fullmatch(ckpt["sha256"])
    ):
        raise InfraError("invalid terminal checkpoint metadata")

    if tree_tar.is_symlink() or not tree_tar.is_file() or tree_tar.stat().st_size != tar_bytes:
        raise InfraError("tree.tar missing or size mismatch vs collected.json")

    observed = hashlib.sha256()
    with tree_tar.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            observed.update(chunk)
    if observed.hexdigest() != ckpt["sha256"]:
        raise InfraError("tree.tar digest mismatch vs collected.json")

    seq = ckpt["sequence"]
except InfraError as exc:
    fail_infra(str(exc))

# From here on, custody integrity is verified; archive format/policy violations are
# candidate outcomes scored at 0.0 with structured fc-status.json.
pending.mkdir(parents=True, exist_ok=True)
artifact_name = "handoff.tar.gz"
dest = pending / artifact_name
try:
    if tar_bytes > max_archive_bytes:
        raise PolicyRejection(
            f"compressed checkpoint ({tar_bytes} bytes) exceeds transfer bound "
            f"({max_archive_bytes} bytes)"
        )
    seen, total_bytes, count = set(), 0, 0
    embedded_period = None
    has_odb = False
    try:
        with tarfile.open(tree_tar, "r:*") as src, \
                dest.open("wb") as raw, \
                gzip.GzipFile("", "wb", fileobj=raw, mtime=0, compresslevel=1) as gz, \
                tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as dst:
            while (m := src.next()) is not None:
                count += 1
                if count > MAX_MEMBERS or not m.isfile() or m.size < 0:
                    raise PolicyRejection(f"disallowed archive member: {m.name}")
                name = safe_member_name(m.name)
                total_bytes += m.size
                if total_bytes > max_uncompressed:
                    raise PolicyRejection(
                        f"archive exceeds {max_uncompressed} byte uncompressed limit"
                    )
                mapped = "clock_period_ps.txt" if name == "period_ps" else name
                if mapped not in ALLOWED:
                    raise PolicyRejection(f"disallowed archive member: {m.name}")
                fh = src.extractfile(m)
                if fh is None:
                    raise PolicyRejection(f"unreadable archive member: {m.name}")
                if name in ("period_ps", "clock_period_ps.txt"):
                    if not fmax_period:
                        raise PolicyRejection("unexpected clock period on fixed-period task")
                    if m.size > 32:
                        raise PolicyRejection("period_ps member exceeds 32 bytes")
                    raw_p = fh.read(33)
                    try:
                        decoded_p = raw_p.decode("ascii").strip()
                    except UnicodeDecodeError as exc:
                        raise PolicyRejection("non-ASCII period_ps member") from exc
                    if not re.fullmatch(r"[1-9][0-9]{0,18}", decoded_p):
                        raise PolicyRejection(f"invalid embedded clock_period_ps: {decoded_p!r}")
                    emb_period = int(decoded_p)
                    if not (1 <= emb_period < 2**63):
                        raise PolicyRejection(f"invalid embedded clock_period_ps: {emb_period}")
                    if embedded_period is not None and embedded_period != emb_period:
                        raise PolicyRejection(
                            "conflicting period members in archive: "
                            f"{embedded_period} vs {emb_period}"
                        )
                    if period_int is not None and period_int != emb_period:
                        raise PolicyRejection(
                            f"conflicting clock_period_ps: env={period_int} vs archive={emb_period}"
                        )
                    embedded_period = emb_period
                    period_int = emb_period
                    if mapped in seen:
                        continue
                    seen.add(mapped)
                    info = tarfile.TarInfo(mapped)
                    info.size = len(raw_p)
                    info.mode = 0o644
                    info.mtime = 0
                    dst.addfile(info, io.BytesIO(raw_p))
                else:
                    if mapped in seen:
                        raise PolicyRejection(f"duplicate archive member: {m.name}")
                    seen.add(mapped)
                    if mapped == "routed.odb":
                        if m.size <= 0:
                            raise PolicyRejection("empty routed.odb in handoff archive")
                        has_odb = True
                    info = tarfile.TarInfo(mapped)
                    info.size = m.size
                    info.mode = 0o644
                    info.mtime = 0
                    dst.addfile(info, fh)
    except (tarfile.TarError, zlib.error, EOFError, OSError) as exc:
        raise PolicyRejection(f"damaged or unreadable checkpoint archive: {exc}") from exc

    if not has_odb:
        raise PolicyRejection("handoff archive is missing canonical routed.odb")
    if fmax_period and period_int is None:
        raise PolicyRejection("handoff archive is missing required period_ps")
except PolicyRejection as exc:
    shutil.rmtree(pending, ignore_errors=True)
    write_zero_verdict()
    write_status(
        {
            "schema_version": 1,
            "state": "rejected_submission",
            "task_id": task_id,
            "checkpoint_sequence": seq,
            "collected_bytes": tar_bytes,
            "reason": "handoff_checkpoint_invalid",
            "detail": str(exc),
        }
    )
    print("REJECTED_SUBMISSION")
    sys.exit(0)

h = hashlib.sha256()
with dest.open("rb") as fh:
    for chunk in iter(lambda: fh.read(CHUNK), b""):
        h.update(chunk)
artifact_sha256 = f"sha256:{h.hexdigest()}"
artifact_bytes = dest.stat().st_size
manifest = {
    "schema_version": "fc-pending-submission-v2",
    "release_version": "1.2.0",
    "task_id": task_id,
    "artifact_path": artifact_name,
    "artifact_sha256": artifact_sha256,
    "artifact_bytes": artifact_bytes,
    "clock_period_ps": period_int,
    "attempt_id": os.environ.get("FC_ATTEMPT_ID") or None,
}
write_atomic(
    pending / "submission_manifest.json",
    (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"),
)
status_payload = {
    "schema_version": 1,
    "state": "awaiting_grading",
    "task_id": task_id,
    "checkpoint_sequence": seq,
    "collected_bytes": tar_bytes,
    "artifact_sha256": artifact_sha256,
    "artifact_bytes": artifact_bytes,
}
if period_int is not None:
    status_payload["period_ps"] = period_int
write_status(status_payload)
print(str(dest))
PY
}

STAGED="$(stage_handoff)"
if [ "${STAGED}" = "NO_SUBMISSION" ] || [ "${STAGED}" = "REJECTED_SUBMISSION" ]; then
  exit 0
fi

api_reachable() {
  "${PY_BIN}" -I - "${API_URL}" <<'PY' >/dev/null 2>&1
import sys, urllib.parse, urllib.request
u = urllib.parse.urlparse(sys.argv[1].rstrip("/") + "/v1/health")
if u.scheme != "https" and not (
    u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
):
    raise SystemExit(1)
urllib.request.urlopen(urllib.request.Request(u.geturl()), timeout=5).read(4096)
PY
}

# Official runs keep credentials on the trusted host and stage offline pending_submission.
# Inline submission requires explicit dev opt-in via FC_ALLOW_INLINE_SUBMIT=1.
if [ "${FC_ALLOW_INLINE_SUBMIT:-0}" = "1" ] \
  && [ -n "${FC_API_KEY:-}" ] \
  && command -v frontierchip >/dev/null 2>&1 \
  && api_reachable; then
  ARGS=(submit "${PENDING_DIR}" --api-url "${API_URL}")
  [ -n "${FC_RUN_ID:-}" ] && ARGS+=(--run-id "${FC_RUN_ID}")
  frontierchip "${ARGS[@]}"
  rm -rf "${PENDING_DIR}"
  exit 0
fi

echo "FrontierChip hosted grading staged for host-side submission."
echo "Saved verified handoff bundle under ${PENDING_DIR}/submission_manifest.json"
echo "Submit from your trusted host with:"
echo "  frontierchip submit <job-dir>"
