#!/usr/bin/env bash
# frontierchip-hosted-stub: fc-hosted-v1
set -euo pipefail

TASK_ID="${FC_TASK_ID:-ultraembedded-jpeg-decoder-power}"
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
  "${PY_BIN}" - "${HANDOFF_DIR}" "${PENDING_DIR}" "${TASK_ID}" <<'PY'
import gzip, hashlib, io, json, os, shutil, sys, tarfile
from pathlib import Path, PurePosixPath

handoff, pending, task_id = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
period_env = os.environ.get("FC_CLOCK_PERIOD_PS") or None
period_int = int(period_env) if period_env else None
if period_int is not None and not (1 <= period_int < 2**63):
    raise SystemExit(f"invalid FC_CLOCK_PERIOD_PS: {period_env!r}")

def reg(p: Path) -> bool:
    return p.is_file() and not p.is_symlink() and p.stat().st_size > 0

def safe_member_name(raw_name: str) -> str:
    if "\x00" in raw_name or raw_name.startswith("/"):
        raise SystemExit(f"disallowed archive path: {raw_name}")
    cleaned = raw_name.removeprefix("./")
    parts = PurePosixPath(cleaned).parts
    if not parts or ".." in parts or len(parts) != 1:
        raise SystemExit(f"disallowed archive path: {raw_name}")
    return parts[0]

ALLOWED = {
    "routed.odb",
    "routed.def",
    "routed.v",
    "clock_period_ps.txt",
    "handoff.json",
    "collected.json",
}
MAX_UNCOMPRESSED = 4_294_967_296
MAX_MEMBERS = 16

tree_tar = handoff / "tree.tar"
collected = handoff / "collected.json"

# Harbor custody mode: collected.json is mandatory (never convert missing or damaged
# custody metadata into an unsigned local 0.0, and never accept loose routed.odb).
if collected.is_symlink() or not collected.is_file():
    raise SystemExit("INFRA_ERROR: missing or invalid collected.json")
try:
    cdoc = json.loads(collected.read_text(encoding="utf-8"))
except (OSError, ValueError) as exc:
    raise SystemExit(f"INFRA_ERROR: unreadable collected.json: {exc}") from exc
if not isinstance(cdoc, dict):
    raise SystemExit("INFRA_ERROR: collected.json must be a JSON object")
ckpt = cdoc.get("checkpoint")
tar_bytes = cdoc.get("tar_bytes")
if (isinstance(ckpt, str) and ckpt in ("collection_failed", "invalid")) or type(tar_bytes) is not int or tar_bytes < 0:
    raise SystemExit(f"INFRA_ERROR: damaged handoff collection ({ckpt!r})")

if tar_bytes == 0:
    if tree_tar.is_symlink() or (tree_tar.exists() and tree_tar.stat().st_size > 0):
        raise SystemExit("INFRA_ERROR: non-empty tree.tar contradicts collected.json tar_bytes=0")
    shutil.rmtree(pending, ignore_errors=True)
    print("NO_SUBMISSION")
    sys.exit(0)

if not reg(tree_tar) or tree_tar.stat().st_size != tar_bytes:
    raise SystemExit("INFRA_ERROR: tree.tar missing or size mismatch vs collected.json")

pending.mkdir(parents=True, exist_ok=True)
artifact_name = "handoff.tar.gz"
dest = pending / artifact_name
seen, total_bytes, count = set(), 0, 0
embedded_period = None
has_odb = False
with tarfile.open(tree_tar, "r:*") as src, \
        dest.open("wb") as raw, \
        gzip.GzipFile("", "wb", fileobj=raw, mtime=0, compresslevel=1) as gz, \
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as dst:
    while (m := src.next()) is not None:
        count += 1
        if count > MAX_MEMBERS or not m.isfile() or m.size < 0:
            raise SystemExit(f"disallowed archive member: {m.name}")
        name = safe_member_name(m.name)
        total_bytes += m.size
        if total_bytes > MAX_UNCOMPRESSED:
            raise SystemExit("archive exceeds 4 GiB uncompressed limit")
        mapped = "clock_period_ps.txt" if name == "period_ps" else name
        if mapped not in ALLOWED:
            raise SystemExit(f"disallowed archive member: {m.name}")
        fh = src.extractfile(m)
        if fh is None:
            raise SystemExit(f"unreadable archive member: {m.name}")
        if name in ("period_ps", "clock_period_ps.txt"):
            if m.size > 32:
                raise SystemExit("period_ps member exceeds 32 bytes")
            raw_p = fh.read(33)
            emb_period = int(raw_p.decode("ascii").strip())
            if not (1 <= emb_period < 2**63):
                raise SystemExit(f"invalid embedded clock_period_ps: {emb_period}")
            if embedded_period is not None and embedded_period != emb_period:
                raise SystemExit(
                    f"conflicting period members in archive: {embedded_period} vs {emb_period}"
                )
            if period_int is not None and period_int != emb_period:
                raise SystemExit(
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
                raise SystemExit(f"duplicate archive member: {m.name}")
            seen.add(mapped)
            if mapped == "routed.odb":
                if m.size <= 0:
                    raise SystemExit("empty routed.odb in handoff archive")
                has_odb = True
            info = tarfile.TarInfo(mapped)
            info.size = m.size
            info.mode = 0o644
            info.mtime = 0
            dst.addfile(info, fh)

if not has_odb:
    dest.unlink(missing_ok=True)
    raise SystemExit("handoff archive is missing canonical routed.odb")

h = hashlib.sha256()
with dest.open("rb") as fh:
    for chunk in iter(lambda: fh.read(1 << 20), b""):
        h.update(chunk)
manifest = {
    "schema_version": "fc-pending-submission-v1",
    "task_id": task_id,
    "artifact_path": artifact_name,
    "artifact_sha256": f"sha256:{h.hexdigest()}",
    "artifact_bytes": dest.stat().st_size,
    "clock_period_ps": period_int,
    "attempt_id": os.environ.get("FC_ATTEMPT_ID") or None,
}
(pending / "submission_manifest.json").write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)
print(str(dest))
PY
}

STAGED="$(stage_handoff)"
if [ "${STAGED}" = "NO_SUBMISSION" ]; then
  # Harbor 0.28.0 requires flat numeric reward.json; rich verdict lives in fc-verdict.json.
  printf '0.0\n' > "${VERIFIER_DIR}/reward.txt"
  printf '{"reward":0.0}\n' > "${VERIFIER_DIR}/reward.json"
  printf '{"failed_gate":"handoff","passed":false,"receipt_id":null,"score":0.0,"score_ticks":0,"submission_id":null,"verifier_digest":null}\n' > "${VERIFIER_DIR}/fc-verdict.json"
  exit 0
fi

api_reachable() {
  "${PY_BIN}" - "${API_URL}" <<'PY' >/dev/null 2>&1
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
if [ "${FC_ALLOW_INLINE_SUBMIT:-0}" = "1" ] && [ -n "${FC_API_KEY:-}" ] && command -v fc-eval >/dev/null 2>&1 && api_reachable; then
  ARGS=(submit "${PENDING_DIR}" --api-url "${API_URL}" --harbor-reward-dir "${VERIFIER_DIR}")
  [ -n "${FC_RUN_ID:-}" ] && ARGS+=(--run-id "${FC_RUN_ID}")
  [ -n "${FC_MODEL_LABEL:-}" ] && ARGS+=(--model-label "${FC_MODEL_LABEL}")
  [ -n "${FC_PUBKEY:-}" ] && ARGS+=(--pubkey "${FC_PUBKEY}")
  [ "${FC_ALLOW_UNPINNED_META:-0}" = "1" ] && ARGS+=(--dev-allow-unpinned-meta)
  fc-eval "${ARGS[@]}"
  rm -rf "${PENDING_DIR}"
  exit 0
fi

echo "FrontierChip hosted grading staged for host-side submission."
echo "Saved verified handoff bundle under ${PENDING_DIR}/submission_manifest.json"
echo "Submit from your trusted host with:"
echo "  fc-eval submit <job-dir>"
