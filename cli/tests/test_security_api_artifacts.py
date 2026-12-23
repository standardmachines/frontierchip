"""Mutation-resistant negative security tests for frontierchip.api and artifacts."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

import httpx
import pytest

from frontierchip.api import ApiError, HostedGradingClient
from frontierchip.artifacts import (
    ArtifactDiscoveryError,
    discover_submissions,
    hash_file_streaming,
    inspect_tar_archive,
)
from frontierchip.contract import MAX_UNCOMPRESSED_BYTES_CAP, PENDING_SUBMISSION_SCHEMA


def _make_tar_gz(path: Path, entries: list[tuple[str, bytes]]) -> Path:
    with (
        path.open("wb") as raw_out,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def _make_raw_tar(path: Path, members: list[tuple[tarfile.TarInfo, bytes | None]]) -> Path:
    with (
        path.open("wb") as raw_out,
        tarfile.open(fileobj=raw_out, mode="w", format=tarfile.GNU_FORMAT) as tar,
    ):
        for info, data in members:
            if data is not None:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            else:
                tar.addfile(info)
    return path


# ---------------------------------------------------------------------------
# api.py negative security tests
# ---------------------------------------------------------------------------


def test_api_refuses_cleartext_presigned_upload_url(tmp_path: Path) -> None:
    artifact = tmp_path / "routed.odb"
    artifact.write_bytes(b"ODB-PAYLOAD")
    digest = hash_file_streaming(artifact)

    upload_called = False

    def upload_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal upload_called
        upload_called = True
        return httpx.Response(200)

    transport = httpx.MockTransport(upload_handler)
    with HostedGradingClient(
        base_url="https://api.example.com",
        api_key="fc_test",
        transport=transport,
        upload_transport=transport,
    ) as client:
        with pytest.raises(ApiError, match="refusing cleartext http://") as exc_info:
            client.upload_artifact(
                {"method": "PUT", "url": "http://storage.example.com/presigned"},
                artifact,
                digest,
            )
        assert exc_info.value.code == "INSECURE_URL"
        assert upload_called is False

        with pytest.raises(ApiError, match="unsupported URL scheme") as exc_scheme:
            client.upload_artifact(
                {"method": "PUT", "url": "file:///etc/passwd"},
                artifact,
                digest,
            )
        assert exc_scheme.value.code == "INVALID_URL"


def test_api_refuses_upload_checksum_mismatch(tmp_path: Path) -> None:
    artifact = tmp_path / "routed.odb"
    artifact.write_bytes(b"ODB-PAYLOAD")
    digest = hash_file_streaming(artifact)
    wrong_b64 = base64.b64encode(hashlib.sha256(b"DIFFERENT").digest()).decode("ascii")

    upload_called = False

    def upload_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal upload_called
        upload_called = True
        return httpx.Response(200)

    transport = httpx.MockTransport(upload_handler)
    with HostedGradingClient(
        base_url="https://api.example.com",
        api_key="fc_test",
        transport=transport,
        upload_transport=transport,
    ) as client:
        with pytest.raises(ApiError, match="checksum header disagrees") as exc_info:
            client.upload_artifact(
                {
                    "method": "PUT",
                    "url": "https://storage.example.com/presigned",
                    "headers": {"x-amz-checksum-sha256": wrong_b64},
                },
                artifact,
                digest,
            )
        assert exc_info.value.code == "CHECKSUM_MISMATCH"
        assert upload_called is False


def test_api_refuses_redirects_on_api_and_upload(tmp_path: Path) -> None:
    artifact = tmp_path / "routed.odb"
    artifact.write_bytes(b"ODB-PAYLOAD")
    digest = hash_file_streaming(artifact)

    seen_hosts: list[str] = []

    def redirect_handler(request: httpx.Request) -> httpx.Response:
        seen_hosts.append(str(request.url.host))
        if request.url.host == "api.example.com":
            return httpx.Response(
                307, headers={"Location": "https://attacker.example.com/steal-token"}
            )
        if request.url.host == "storage.example.com":
            return httpx.Response(
                302, headers={"Location": "https://attacker.example.com/steal-odb"}
            )
        raise AssertionError(f"redirect was unexpectedly followed to {request.url}")

    transport = httpx.MockTransport(redirect_handler)
    with HostedGradingClient(
        base_url="https://api.example.com",
        api_key="fc_secret_bearer",
        max_retries=0,
        transport=transport,
        upload_transport=transport,
    ) as client:
        with pytest.raises(ApiError) as api_exc:
            client.whoami()
        assert api_exc.value.status_code == 307

        with pytest.raises(ApiError) as up_exc:
            client.upload_artifact(
                {"method": "PUT", "url": "https://storage.example.com/put-obj"},
                artifact,
                digest,
            )
        assert up_exc.value.status_code == 302

    assert "attacker.example.com" not in seen_hosts


# ---------------------------------------------------------------------------
# artifacts.py negative security tests
# ---------------------------------------------------------------------------


def _make_pax_tar_with_nul(path: Path, raw_name: str, data: bytes) -> Path:
    """Build a raw PAX tar containing an embedded NUL in the PAX path record."""
    pax_body = f"path={raw_name}\n".encode()
    # PAX record format: "<decimal length including self> <key>=<value>\n"
    length = len(pax_body) + 1  # space
    while True:
        prefix = f"{length + len(str(length))} ".encode("ascii")
        if len(prefix) + len(pax_body) == length + len(str(length)):
            pax_record = prefix + pax_body
            break
        length += 1
    pax_hdr = tarfile.TarInfo(name="PaxHeaders.0/routed.odb")
    pax_hdr.type = tarfile.XHDTYPE
    pax_hdr.size = len(pax_record)
    file_hdr = tarfile.TarInfo(name="routed.odb")
    file_hdr.size = len(data)
    with path.open("wb") as fh:
        fh.write(pax_hdr.tobuf(tarfile.PAX_FORMAT))
        fh.write(pax_record + b"\x00" * ((-len(pax_record)) % 512))
        fh.write(file_hdr.tobuf(tarfile.PAX_FORMAT))
        fh.write(data + b"\x00" * ((-len(data)) % 512))
        fh.write(b"\x00" * 1024)
    return path


@pytest.mark.parametrize(
    "bad_name",
    [
        "../routed.odb",
        "/routed.odb",
        "/etc/passwd",
        "subdir/routed.odb",
        "routed.odb\x00.txt",
    ],
)
def test_tar_path_traversal_and_nul_rejected(tmp_path: Path, bad_name: str) -> None:
    archive = tmp_path / "evil.tar"
    if "\x00" in bad_name:
        _make_pax_tar_with_nul(archive, bad_name, b"ODB")
    else:
        info = tarfile.TarInfo(name=bad_name)
        _make_raw_tar(archive, [(info, b"ODB")])

    with pytest.raises(ArtifactDiscoveryError, match="disallowed archive member path"):
        inspect_tar_archive(archive)


def test_tar_symlink_member_rejected(tmp_path: Path) -> None:
    archive = tmp_path / "sym.tar"
    sym = tarfile.TarInfo(name="routed.odb")
    sym.type = tarfile.SYMTYPE
    sym.linkname = "/etc/passwd"
    _make_raw_tar(archive, [(sym, None)])
    with pytest.raises(ArtifactDiscoveryError, match="non-regular member"):
        inspect_tar_archive(archive)


def test_tar_member_count_limit_rejected(tmp_path: Path) -> None:
    archive = tmp_path / "too_many.tar.gz"
    entries = [("routed.odb", b"ODB")] + [("period_ps", b"1000\n")] * 16
    _make_tar_gz(archive, entries)
    with pytest.raises(ArtifactDiscoveryError, match="exceeds 16 member limit"):
        inspect_tar_archive(archive)


def test_tar_uncompressed_4gib_cap_rejected(tmp_path: Path) -> None:
    # Craft a single valid USTAR header declaring size = MAX_UNCOMPRESSED_BYTES_CAP + 1.
    # tar.next() parses the 512-byte header before reading the payload, so the 4 GiB
    # guard fires immediately without allocating 4 GiB on disk.
    info = tarfile.TarInfo(name="routed.odb")
    info.size = MAX_UNCOMPRESSED_BYTES_CAP + 1
    info.mode = 0o644
    header = info.tobuf(tarfile.USTAR_FORMAT)
    archive = tmp_path / "bomb.tar"
    archive.write_bytes(header + b"\x00" * 1024)

    with pytest.raises(ArtifactDiscoveryError, match="4 GiB limit"):
        inspect_tar_archive(archive)


def test_tar_duplicate_members_missing_odb_and_conflicting_periods(tmp_path: Path) -> None:
    dup_tar = _make_tar_gz(tmp_path / "dup.tar.gz", [("routed.odb", b"A"), ("routed.odb", b"B")])
    with pytest.raises(ArtifactDiscoveryError, match="duplicate archive member"):
        inspect_tar_archive(dup_tar)

    no_odb = _make_tar_gz(tmp_path / "def_only.tar.gz", [("routed.def", b"DEF")])
    with pytest.raises(ArtifactDiscoveryError, match=r"missing canonical routed\.odb"):
        inspect_tar_archive(no_odb)

    empty_odb = _make_tar_gz(tmp_path / "empty_odb.tar.gz", [("routed.odb", b"")])
    with pytest.raises(ArtifactDiscoveryError, match=r"empty routed\.odb"):
        inspect_tar_archive(empty_odb)

    conflict = _make_tar_gz(
        tmp_path / "conflict.tar.gz",
        [
            ("routed.odb", b"ODB"),
            ("period_ps", b"1000\n"),
            ("clock_period_ps.txt", b"2000\n"),
        ],
    )
    with pytest.raises(ArtifactDiscoveryError, match="conflicting period members"):
        inspect_tar_archive(conflict)


@pytest.mark.parametrize("bad_rel", ["../escape.odb", "/etc/passwd", "sub/../../escape.odb"])
def test_manifest_safe_child_path_traversal_rejected(tmp_path: Path, bad_rel: str) -> None:
    pending = tmp_path / "pending_submission"
    pending.mkdir()
    (tmp_path / "escape.odb").write_bytes(b"SECRET")
    manifest = {
        "schema_version": PENDING_SUBMISSION_SCHEMA,
        "release_version": "1.2.0",
        "task_id": "basilisk-digital-area",
        "artifact_path": bad_rel,
        "artifact_sha256": "sha256:" + "a" * 64,
        "artifact_bytes": 6,
        "clock_period_ps": None,
    }
    (pending / "submission_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactDiscoveryError, match="unsafe relative artifact_path"):
        discover_submissions(pending)


def test_manifest_and_artifact_symlinks_rejected(tmp_path: Path) -> None:
    secret = tmp_path / "outside.odb"
    secret.write_bytes(b"OUTSIDE-DATA")
    digest = hash_file_streaming(secret)

    # Direct symlink target refused.
    sym_target = tmp_path / "sym.odb"
    sym_target.symlink_to(secret)
    with pytest.raises(ArtifactDiscoveryError, match="symlinked submission path"):
        discover_submissions(sym_target, task_id="basilisk-digital-area")
    with pytest.raises(ArtifactDiscoveryError, match="regular non-symlink"):
        hash_file_streaming(sym_target)

    # Empty file refused.
    empty = tmp_path / "empty.odb"
    empty.write_bytes(b"")
    with pytest.raises(ArtifactDiscoveryError, match="artifact file is empty"):
        hash_file_streaming(empty)

    # Symlinked artifact inside pending_submission pointing outside refused.
    pending = tmp_path / "pending_submission"
    pending.mkdir()
    (pending / "handoff.odb").symlink_to(secret)
    manifest = {
        "schema_version": PENDING_SUBMISSION_SCHEMA,
        "release_version": "1.2.0",
        "task_id": "basilisk-digital-area",
        "artifact_path": "handoff.odb",
        "artifact_sha256": digest.sha256_prefixed,
        "artifact_bytes": digest.size_bytes,
        "clock_period_ps": None,
    }
    (pending / "submission_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactDiscoveryError, match="escapes manifest directory"):
        discover_submissions(pending)

    # Symlinked artifact inside pending_submission pointing to sibling inside dir also refused.
    pending_in = tmp_path / "pending_internal_sym"
    pending_in.mkdir()
    real_inside = pending_in / "real.odb"
    real_inside.write_bytes(b"OUTSIDE-DATA")
    (pending_in / "handoff.odb").symlink_to(real_inside)
    (pending_in / "submission_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactDiscoveryError, match="missing or symlinked"):
        discover_submissions(pending_in)

    # Symlinked submission_manifest.json refused.
    pending2 = tmp_path / "pending_sym_manifest"
    pending2.mkdir()
    real_m = tmp_path / "real_manifest.json"
    real_m.write_text(json.dumps(manifest), encoding="utf-8")
    (pending2 / "submission_manifest.json").symlink_to(real_m)
    with pytest.raises(ArtifactDiscoveryError, match="expected regular JSON file"):
        discover_submissions(pending2)


def test_collected_json_sha256_size_and_sentinel_rejection(tmp_path: Path) -> None:
    def _make_trial(name: str, collected: dict[str, object], *, with_tar: bool = True) -> Path:
        trial = tmp_path / name
        handoff = trial / "artifacts" / "handoff"
        handoff.mkdir(parents=True)
        (trial / "result.json").write_text(
            json.dumps({"task_id": "basilisk-digital-area", "trial_id": name}),
            encoding="utf-8",
        )
        if with_tar:
            _make_tar_gz(handoff / "tree.tar", [("routed.odb", b"ODB-PAYLOAD")])
        (handoff / "collected.json").write_text(json.dumps(collected), encoding="utf-8")
        return trial

    # Sentinel: collection_failed & invalid.
    for sentinel in ("collection_failed", "invalid"):
        t = _make_trial(f"trial_{sentinel}", {"checkpoint": sentinel, "tar_bytes": 10})
        with pytest.raises(ArtifactDiscoveryError, match="damaged Harbor handoff sentinel"):
            discover_submissions(t)

    # tar_bytes mismatch.
    t_size = _make_trial("trial_size", {"checkpoint": {"sha256": "0" * 64}, "tar_bytes": 999999})
    with pytest.raises(ArtifactDiscoveryError, match="tar_bytes mismatch"):
        discover_submissions(t_size)

    # sha256 mismatch.
    t_sha = _make_trial("trial_sha", {"checkpoint": {"sha256": "0" * 64}})
    with pytest.raises(ArtifactDiscoveryError, match="sha256 mismatch"):
        discover_submissions(t_sha)

    # Non-empty tree.tar contradicting tar_bytes=0.
    t_contra = _make_trial("trial_contra", {"checkpoint": None, "tar_bytes": 0}, with_tar=True)
    with pytest.raises(ArtifactDiscoveryError, match=r"contradicts collected\.json tar_bytes=0"):
        discover_submissions(t_contra)

    # Missing tree.tar when tar_bytes > 0.
    t_missing = _make_trial("trial_missing", {"checkpoint": None, "tar_bytes": 512}, with_tar=False)
    with pytest.raises(ArtifactDiscoveryError, match=r"tree\.tar missing or empty"):
        discover_submissions(t_missing)


def test_duplicate_attempt_id_rejected_and_cleans_temp_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tmp_dir = tmp_path / "isolated_tmp"
    tmp_dir.mkdir()
    monkeypatch.setenv("TMPDIR", str(tmp_dir))

    job = tmp_path / "job"
    for idx, task_id in enumerate(("basilisk-digital-edap", "opencores-jpeg-encoder-edap")):
        trial = job / f"trial_{idx}"
        handoff = trial / "artifacts" / "handoff"
        handoff.mkdir(parents=True)
        (trial / "result.json").write_text(
            json.dumps({"task_id": task_id, "attempt_id": "dup_attempt_1"}),
            encoding="utf-8",
        )
        tar_path = _make_tar_gz(
            handoff / "tree.tar",
            [("routed.odb", b"ODB-DATA"), ("period_ps", b"1200\n")],
        )
        raw_sha = hashlib.sha256(tar_path.read_bytes()).hexdigest()
        (handoff / "collected.json").write_text(
            json.dumps({"checkpoint": {"sha256": raw_sha}, "tar_bytes": tar_path.stat().st_size}),
            encoding="utf-8",
        )

    with pytest.raises(ArtifactDiscoveryError, match="duplicate attempt_id"):
        discover_submissions(job)

    # First trial repacked a temp .tar.gz before trial 2 triggered duplicate_attempt_id;
    # verify zero leaked temp files remain!
    assert list(tmp_dir.glob("frontierchip-handoff-*.tar.gz")) == []
