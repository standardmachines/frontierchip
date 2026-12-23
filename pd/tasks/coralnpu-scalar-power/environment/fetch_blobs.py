#!/usr/bin/python3 -I
"""Verify pre-materialized workspace blobs or auto-fetch SHA-256-pinned HF blobs."""

from __future__ import annotations

import argparse
import grp
import hashlib
import json
import os
import pwd
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

WORKSPACE_PREFIX = "environment/workspace/"
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_MODE_RE = re.compile(r"^[0-7]{3,4}$")
_CHUNK_BYTES = 1 << 20


class BlobFetchError(RuntimeError):
    """Raised when blob manifest validation, fetching, or SHA-256 verification fails."""


@dataclass(frozen=True)
class BlobEntry:
    rel_path: str
    sha256: str
    size: int
    mode: int


def _validate_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme == "https" and parsed.netloc:
        return cleaned
    if parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"):
        return cleaned
    raise BlobFetchError(
        f"blob base URL must use https:// (or loopback http:// for local tests), got {url!r}"
    )


def _safe_workspace_rel(raw_path: object) -> str:
    if not isinstance(raw_path, str) or not raw_path.startswith(WORKSPACE_PREFIX):
        raise BlobFetchError(f"blob path must stay under {WORKSPACE_PREFIX!r}, got {raw_path!r}")
    rel = raw_path.removeprefix(WORKSPACE_PREFIX)
    if not rel or "\x00" in rel or rel.startswith("/") or "\\" in rel:
        raise BlobFetchError(f"unsafe blob relative path: {raw_path!r}")
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise BlobFetchError(f"disallowed path traversal in blob path: {raw_path!r}")
    return rel


def parse_manifest(manifest_path: Path) -> tuple[str | None, list[BlobEntry]]:
    """Load and validate blobs.json strictly (workspace-only paths and 64-hex SHA-256)."""
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise BlobFetchError(f"blob manifest missing or not a regular file: {manifest_path}")
    try:
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BlobFetchError(f"invalid JSON in {manifest_path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise BlobFetchError(f"blob manifest must be a JSON object: {manifest_path}")
    schema = doc.get("schema_version")
    if isinstance(schema, bool) or schema != 1:
        raise BlobFetchError(f"unsupported blob manifest schema_version: {schema!r}")
    raw_base_url = doc.get("base_url")
    if raw_base_url is not None and not isinstance(raw_base_url, str):
        raise BlobFetchError("blob manifest base_url must be a string when present")
    raw_files = doc.get("files")
    if not isinstance(raw_files, list):
        raise BlobFetchError("blob manifest files must be a list")

    entries: list[BlobEntry] = []
    seen_paths: set[str] = set()
    for item in raw_files:
        if not isinstance(item, dict):
            raise BlobFetchError("blob manifest entry must be an object")
        rel = _safe_workspace_rel(item.get("path"))
        if rel in seen_paths:
            raise BlobFetchError(f"duplicate blob path in manifest: {rel!r}")
        seen_paths.add(rel)

        sha = item.get("sha256")
        if not isinstance(sha, str) or not _HEX64_RE.fullmatch(sha):
            raise BlobFetchError(f"invalid sha256 for {rel!r}: {sha!r}")

        size = item.get("size")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise BlobFetchError(f"invalid size for {rel!r}: {size!r}")

        mode_raw = item.get("mode", "0644")
        if not isinstance(mode_raw, str) or not _MODE_RE.fullmatch(mode_raw):
            raise BlobFetchError(f"invalid mode for {rel!r}: {mode_raw!r}")
        mode = int(mode_raw, 8) & 0o777
        entries.append(BlobEntry(rel_path=rel, sha256=sha, size=size, mode=mode))

    return raw_base_url, entries


def _resolve_owner(owner: str | None) -> tuple[int, int] | None:
    if not owner or os.geteuid() != 0:
        return None
    if ":" not in owner:
        raise BlobFetchError(f"--owner must be user:group, got {owner!r}")
    user_name, group_name = owner.split(":", 1)
    try:
        uid = int(user_name) if user_name.isdigit() else pwd.getpwnam(user_name).pw_uid
        gid = int(group_name) if group_name.isdigit() else grp.getgrnam(group_name).gr_gid
    except KeyError as exc:
        raise BlobFetchError(f"unknown --owner {owner!r}: {exc}") from exc
    return uid, gid


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ensure_parent_dirs(dest: Path, workspace: Path, owner_ids: tuple[int, int] | None) -> None:
    to_create: list[Path] = []
    cur = dest.parent
    while cur != workspace:
        if cur.is_symlink():
            raise BlobFetchError(f"refusing symlink directory inside workspace: {cur}")
        if not cur.exists():
            to_create.append(cur)
        cur = cur.parent
    for directory in reversed(to_create):
        directory.mkdir(mode=0o755, exist_ok=True)
        if owner_ids is not None:
            os.chown(directory, owner_ids[0], owner_ids[1])


def _verify_existing(dest: Path, entry: BlobEntry, owner_ids: tuple[int, int] | None) -> None:
    if dest.is_symlink() or not dest.is_file():
        raise BlobFetchError(f"existing path is not a regular file: {dest}")
    actual_size = dest.stat().st_size
    if actual_size != entry.size:
        raise BlobFetchError(
            f"pre-materialized size mismatch for {entry.rel_path}: "
            f"got {actual_size}, expected {entry.size}"
        )
    actual_sha = _sha256_file(dest)
    if actual_sha != entry.sha256:
        raise BlobFetchError(
            f"pre-materialized SHA-256 mismatch for {entry.rel_path}: "
            f"got {actual_sha}, expected {entry.sha256}"
        )
    os.chmod(dest, entry.mode)
    if owner_ids is not None:
        os.chown(dest, owner_ids[0], owner_ids[1])


def _download_verified(
    url: str,
    dest: Path,
    entry: BlobEntry,
    *,
    workspace: Path,
    owner_ids: tuple[int, int] | None,
    retries: int,
    timeout: float,
) -> None:
    _ensure_parent_dirs(dest, workspace, owner_ids)
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        tmp_path: Path | None = None
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "frontierchip-blob-fetch/1.1"}
            )
            fd, tmp_name = tempfile.mkstemp(prefix=".fc-blob.", dir=dest.parent)
            tmp_path = Path(tmp_name)
            digest = hashlib.sha256()
            total = 0
            try:
                with os.fdopen(fd, "wb") as out, urllib.request.urlopen(
                    req, timeout=timeout
                ) as resp:
                    while True:
                        chunk = resp.read(_CHUNK_BYTES)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > entry.size:
                            raise BlobFetchError(
                                f"downloaded blob exceeds expected size for {entry.rel_path}: "
                                f">{entry.size} bytes from {url}"
                            )
                        digest.update(chunk)
                        out.write(chunk)
                    out.flush()
            except BlobFetchError:
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < retries:
                    time.sleep(min(1.0 * (2**attempt), 8.0))
                    continue
                raise BlobFetchError(
                    f"failed to fetch {entry.rel_path} from {url} after "
                    f"{retries + 1} attempt(s): {exc}"
                ) from exc

            if total != entry.size:
                raise BlobFetchError(
                    f"downloaded size mismatch for {entry.rel_path}: "
                    f"got {total}, expected {entry.size} from {url}"
                )
            actual_sha = digest.hexdigest()
            if actual_sha != entry.sha256:
                raise BlobFetchError(
                    f"downloaded SHA-256 mismatch for {entry.rel_path}: "
                    f"got {actual_sha}, expected {entry.sha256} from {url}"
                )
            os.chmod(tmp_path, entry.mode)
            if owner_ids is not None:
                os.chown(tmp_path, owner_ids[0], owner_ids[1])
            os.replace(tmp_path, dest)
            tmp_path = None
            return
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
    raise BlobFetchError(f"failed to fetch {entry.rel_path}: {last_error}")


def materialize_blobs(
    manifest_path: Path,
    workspace: Path,
    *,
    base_url: str | None = None,
    owner: str | None = None,
    workers: int = 4,
    retries: int = 3,
    timeout: float = 120.0,
) -> tuple[int, int]:
    """Verify pre-materialized blobs or fetch missing blobs; return (verified, fetched)."""
    if workers < 1:
        raise BlobFetchError("--workers must be >= 1")
    if retries < 0:
        raise BlobFetchError("--retries must be >= 0")
    if timeout <= 0:
        raise BlobFetchError("--timeout must be > 0")

    manifest_base_url, entries = parse_manifest(manifest_path)
    if not entries:
        return 0, 0

    workspace_resolved = workspace.resolve()
    if not workspace_resolved.is_dir():
        raise BlobFetchError(f"workspace directory does not exist: {workspace}")
    owner_ids = _resolve_owner(owner)

    verified = 0
    missing: list[tuple[BlobEntry, Path]] = []
    for entry in entries:
        dest = workspace_resolved / entry.rel_path
        resolved_parent = dest.parent.resolve()
        if not resolved_parent.is_relative_to(workspace_resolved):
            raise BlobFetchError(f"blob path escapes workspace: {entry.rel_path!r}")
        if dest.exists() or dest.is_symlink():
            _verify_existing(dest, entry, owner_ids)
            verified += 1
        else:
            missing.append((entry, dest))

    if not missing:
        return verified, 0

    raw_url = base_url or os.environ.get("FC_BLOB_BASE_URL") or manifest_base_url
    if not raw_url:
        raise BlobFetchError(
            f"{len(missing)} workspace blob(s) missing and no base_url configured in "
            f"{manifest_path} or --base-url"
        )
    resolved_base_url = _validate_base_url(raw_url)

    max_workers = min(workers, len(missing))
    if max_workers == 1:
        for entry, dest in missing:
            _download_verified(
                f"{resolved_base_url}/{entry.sha256}",
                dest,
                entry,
                workspace=workspace_resolved,
                owner_ids=owner_ids,
                retries=retries,
                timeout=timeout,
            )
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {
                pool.submit(
                    _download_verified,
                    f"{resolved_base_url}/{entry.sha256}",
                    dest,
                    entry,
                    workspace=workspace_resolved,
                    owner_ids=owner_ids,
                    retries=retries,
                    timeout=timeout,
                ): entry
                for entry, dest in missing
            }
            for future in as_completed(futures):
                future.result()

    return verified, len(missing)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fetch_blobs.py",
        description="Verify pre-materialized workspace blobs or auto-fetch SHA-pinned HF blobs.",
    )
    parser.add_argument("--manifest", type=Path, required=True, help="Path to blobs.json")
    parser.add_argument("--workspace", type=Path, required=True, help="Target workspace directory")
    parser.add_argument("--base-url", default=None, help="Override blob base URL")
    parser.add_argument("--owner", default=None, help="Target user:group when running as root")
    parser.add_argument("--workers", type=int, default=4, help="Parallel download workers")
    parser.add_argument("--retries", type=int, default=3, help="Retries for transient errors")
    parser.add_argument("--timeout", type=float, default=120.0, help="HTTP timeout in seconds")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        verified, fetched = materialize_blobs(
            args.manifest,
            args.workspace,
            base_url=args.base_url,
            owner=args.owner,
            workers=args.workers,
            retries=args.retries,
            timeout=args.timeout,
        )
    except BlobFetchError as exc:
        print(f"fetch_blobs: {exc}", file=sys.stderr)
        return 1
    print(f"fetch_blobs: ok (verified={verified}, fetched={fetched})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
