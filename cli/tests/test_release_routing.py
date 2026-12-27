"""Each layout must reach the grader for its own release, and only that grader."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from test_client import (
    _TEST_VERIFIER_DIGEST,
    _make_keypair,
    _sample_receipt_payload,
    _sign_document,
)

from frontierchip.cli import main
from frontierchip.contract import CURRENT_RELEASE, RELEASE_API_URLS, RELEASE_HEADER

TASK = "basilisk-digital-area"
ODB = b"ROUTED-ODB"
OLD, NEW = "1.1.1", CURRENT_RELEASE
# Patch releases of the current version: an earlier one, and one that this client has never seen.
PATCHES = ("1.2.0", "1.2.99")


@pytest.fixture(autouse=True)
def _clean_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FC_API_URL", raising=False)
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")
    monkeypatch.chdir(tmp_path)


class Graders:
    """Both graders behind one transport. They share a signing key and verifier digest."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        *,
        served: str = NEW,
        receipt_release: str | None = None,
    ) -> None:
        self.private, key = _make_keypair()
        self.key, self.key_id, self.receipt_release = key, key.key_id, receipt_release
        self.requests: list[tuple[str, str]] = []
        monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (key,))
        self.built_for: list[str | None] = []
        self.run_create_bodies: list[dict[str, Any]] = []
        # All releases share one public address. A test address shows where a request went.
        monkeypatch.setitem(RELEASE_API_URLS, "1.1", "https://old-release.example.test")
        monkeypatch.setitem(RELEASE_API_URLS, "1.5", "https://v15-release.example.test")
        self.served = {
            RELEASE_API_URLS["1.1"]: OLD,
            RELEASE_API_URLS["1.2"]: served,
            RELEASE_API_URLS["1.5"]: "1.5.0",
        }

    def __call__(self, request: httpx.Request) -> httpx.Response:
        host = f"https://{request.url.host}"
        release = self.served[host]
        self.requests.append((release, f"{request.method} {request.url.path}"))
        path = request.url.path
        if path == "/v1/meta":
            meta = {
                "benchmark_release": release,
                "certified_verifier_digest": _TEST_VERIFIER_DIGEST,
            }
            return httpx.Response(200, json=meta)
        if path == "/v1/auth/whoami":
            return httpx.Response(200, json={"org_id": "org_test"})
        payload = _sample_receipt_payload(
            task_id=TASK,
            block_id="basilisk-digital",
            objective="area",
            artifact_sha256="sha256:" + hashlib.sha256(ODB).hexdigest(),
            artifact_bytes=len(ODB),
            clock_period_ps=None,
        )
        payload["release_version"] = self.receipt_release or release
        if path == "/v1/submissions/init":
            self.built_for.append(request.headers.get(RELEASE_HEADER))
            upload = {"method": "PUT", "url": f"{host}/upload"}
            body = {"submission_id": payload["submission_id"], "upload": upload}
            return httpx.Response(200, json=body)
        if path == "/upload":
            return httpx.Response(200)
        if path == "/v1/runs":
            req_body = json.loads(request.read().decode("utf-8"))
            self.run_create_bodies.append(req_body)
            is_v15 = release.startswith("1.5.")
            run: dict[str, Any] = {
                "run_id": "run_" + "0" * 32,
                "model_label": req_body.get("model_label", "m"),
                "split": req_body.get("split", "public"),
                "expected_task_count": 30 if is_v15 else 120,
                "single_attempt_policy": req_body.get("single_attempt_policy", not is_v15),
            }
            if "attempts_per_task" in req_body:
                run["attempts_per_task"] = req_body["attempts_per_task"]
            return httpx.Response(200, json=run)
        keys = ("submission_id", "task_id", "passed", "failed_gate", "score_ticks", "score",
                "points", "metrics", "verifier_digest")  # fmt: skip
        receipt = _sign_document(self.private, self.key_id, "receipt", payload)
        view: dict[str, Any] = {key: payload[key] for key in keys}
        return httpx.Response(200, json={**view, "status": "completed", "receipt": receipt})

    @property
    def releases(self) -> set[str]:
        return {release for release, _ in self.requests}

    @property
    def uploads(self) -> int:
        return sum(call == "PUT /upload" for _, call in self.requests)


def _trial(root: Path, release: str) -> Path:
    pending = root / "verifier" / "pending_submission"
    pending.mkdir(parents=True)
    (pending / "routed.odb").write_bytes(ODB)
    manifest: dict[str, Any] = {
        "schema_version": "fc-pending-submission-v1",
        "task_id": TASK,
        "artifact_path": "routed.odb",
        "artifact_sha256": "sha256:" + hashlib.sha256(ODB).hexdigest(),
        "artifact_bytes": len(ODB),
        "clock_period_ps": None,
    }
    if release != OLD:
        manifest.update(schema_version="fc-pending-submission-v2", release_version=release)
    (pending / "submission_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _submit(graders: Graders, *args: str) -> int:
    transport = httpx.MockTransport(graders)
    return main(["submit", *args, "--json"], transport=transport, upload_transport=transport)


@pytest.mark.parametrize("release", [OLD, NEW])
def test_trial_goes_to_its_own_grader(
    release: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graders = Graders(monkeypatch)
    trial = _trial(tmp_path / "trial", release)
    assert _submit(graders, str(trial)) == 0
    assert graders.releases == {release}
    assert (trial / "verifier" / "reward.txt").is_file()


@pytest.mark.parametrize("built_for", PATCHES)
@pytest.mark.parametrize("served", [NEW, *PATCHES])
def test_a_patch_release_needs_no_new_client(
    served: str, built_for: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The grader learns what each layout was built for, and decides whether it can grade it."""
    graders = Graders(monkeypatch, served=served)
    trial = _trial(tmp_path / "job" / "trial", built_for)
    _trial(tmp_path / "job" / "other", NEW)
    assert _submit(graders, str(trial)) == 0
    assert graders.built_for == [built_for]
    receipt = json.loads((trial / "verifier" / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["payload"]["release_version"] == served
    # One job may hold trials of several patch releases.
    assert _submit(graders, str(tmp_path / "job")) == 0
    assert graders.built_for == [built_for, NEW]


def test_a_wait_that_a_patch_release_interrupted_can_be_resumed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trial = _trial(tmp_path / "trial", "1.2.0")
    graders = Graders(monkeypatch, served="1.2.0")
    monkeypatch.setattr("frontierchip.cli.write_receipt", _interrupt)
    with pytest.raises(KeyboardInterrupt):
        _submit(graders, str(trial))
    monkeypatch.undo()
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")
    later = Graders(monkeypatch, served=NEW, receipt_release="1.2.0")
    later.private, later.key_id = graders.private, graders.key_id
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (graders.key,))
    assert _submit(later, str(trial)) == 0
    assert (graders.uploads, later.uploads) == (1, 0)
    # Its receipt is kept too: a later release never grades a finished layout again by itself.
    assert _submit(later, str(trial)) == 0
    assert later.uploads == 0


def _interrupt(*_args: object) -> None:
    raise KeyboardInterrupt


def test_the_graders_refusal_is_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    graders = Graders(monkeypatch, served="1.2.99")
    message = "Release 1.2.99 can't grade a layout built for 1.2.0"

    def refuse(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/submissions/init":
            error = {"code": "RELEASE_NOT_GRADED", "message": message}
            return httpx.Response(409, json={"error": error})
        return graders(request)

    transport = httpx.MockTransport(refuse)
    trial = str(_trial(tmp_path / "trial", "1.2.0"))
    assert main(["submit", trial], transport=transport, upload_transport=transport) == 1
    assert message in capsys.readouterr().err
    assert graders.uploads == 0


def test_every_release_has_the_same_public_address() -> None:
    assert set(RELEASE_API_URLS.values()) == {"https://api.frontierchip.standardmachines.com"}


def test_wrong_grader_is_refused_before_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An FC_API_URL left over from 1.1.1 must not grade a 1.2.1 layout."""
    graders = Graders(monkeypatch)
    monkeypatch.setenv("FC_API_URL", RELEASE_API_URLS["1.1"])
    assert _submit(graders, str(_trial(tmp_path / "trial", NEW))) == 1
    assert "grades release 1.1.1" in json.loads(capsys.readouterr().out)["error"]
    assert graders.uploads == 0


def test_receipt_from_another_release_writes_no_reward(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    trial = _trial(tmp_path / "trial", NEW)
    assert _submit(Graders(monkeypatch, receipt_release=OLD), str(trial)) == 1
    assert "signed receipt is for release" in capsys.readouterr().out
    assert not (trial / "verifier" / "reward.txt").exists()
    assert not (trial / "verifier" / "receipt.json").exists()


def test_saved_receipt_is_reused_only_within_its_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graders = Graders(monkeypatch)
    out = ["--out-dir", str(tmp_path / "receipts")]
    odb = tmp_path / "routed.odb"
    odb.write_bytes(ODB)
    single = [str(odb), "--task", TASK, *out]
    for release, uploads in ((OLD, 1), (OLD, 1), (NEW, 2), (NEW, 2)):
        assert _submit(graders, *single, "--release", release) == 0
        assert graders.uploads == uploads
    # The 1.1.1 receipt is still there, where `summarize` doesn't mix it with 1.2.1.
    (saved,) = (tmp_path / "receipts").glob(f"{TASK}.receipt.json")
    (kept,) = (tmp_path / "receipts").glob(f"{TASK}.receipt.json.*.superseded")
    releases = [json.loads(p.read_text())["payload"]["release_version"] for p in (saved, kept)]
    assert releases == [NEW, OLD]


def test_layout_without_a_release_needs_the_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    graders = Graders(monkeypatch)
    odb = tmp_path / "routed.odb"
    odb.write_bytes(ODB)
    assert _submit(graders, str(odb), "--task", TASK) == 1
    assert "pass --release" in json.loads(capsys.readouterr().out)["error"]
    assert graders.requests == []


@pytest.mark.parametrize(
    ("releases", "flag", "message"),
    [
        ((OLD, NEW), [], "submit each separately"),
        ((NEW,), ["--release", OLD], "conflicts"),
        (("1.3.0",), [], "upgrade the frontierchip CLI"),
        (("1.2",), [], "upgrade the frontierchip CLI"),
    ],
)
def test_ambiguous_or_unknown_releases_are_refused(
    releases: tuple[str, ...],
    flag: list[str],
    message: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    graders = Graders(monkeypatch)
    for number, release in enumerate(releases):
        _trial(tmp_path / "job" / f"trial-{number}", release)
    assert _submit(graders, str(tmp_path / "job"), *flag) == 1
    assert message in capsys.readouterr().out
    assert graders.requests == []


@pytest.mark.parametrize(
    ("checkout", "flag", "expected"),
    [
        (None, None, NEW),
        (OLD, None, OLD),
        (NEW, None, NEW),
        (OLD, NEW, NEW),
        ("1.5.0", None, "1.5.0"),
        (NEW, "1.5.0", "1.5.0"),
    ],
)
def test_run_create_follows_the_flag_then_the_checkout(
    checkout: str | None,
    flag: str | None,
    expected: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    graders = Graders(monkeypatch)
    if checkout is not None:
        (tmp_path / "repo" / "pd" / "tasks").mkdir(parents=True)
        (tmp_path / "repo" / "pd" / "index.json").write_text("{}", encoding="utf-8")
        (tmp_path / "repo" / "pd" / "RELEASE").write_text(f"{checkout}\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path / "repo" / "pd")
    args = ["run", "create", "--model-label", "m", *(["--release", flag] if flag else [])]
    assert main(args, transport=httpx.MockTransport(graders)) == 0
    assert graders.releases == {expected}
    req = graders.run_create_bodies[-1]
    if expected.startswith("1.5."):
        assert req["single_attempt_policy"] is False
        assert req["attempts_per_task"] == 2
    else:
        assert req["single_attempt_policy"] is True
        assert "attempts_per_task" not in req
