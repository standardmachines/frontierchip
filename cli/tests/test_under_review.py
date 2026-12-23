"""A held result must not be resubmitted, scored or reported as a failed layout."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from test_release_routing import NEW, TASK, Graders, _trial

from frontierchip.cli import build_parser, main

SUBMISSION = {"status": "failed", "failed_gate": "infra_error", "passed": False, "receipt": None}


class FailingGrader(Graders):
    """A 1.2.0 grader that ends every submission without a verdict."""

    under_review: Any = True
    status_check: int | None = None
    running = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        response = super().__call__(request)
        if self.status_check and request.method == "GET" and "/submissions/" in request.url.path:
            return httpx.Response(self.status_check, json={})
        body = response.json() if response.content else {}
        if "receipt" not in body:
            return response
        body = {key: None for key in body} | SUBMISSION | {"submission_id": body["submission_id"],
                "task_id": body["task_id"], "under_review": self.under_review}  # fmt: skip
        if self.running:
            body |= {"status": "running", "failed_gate": None, "passed": None}
        return httpx.Response(200, json=body)


@pytest.fixture
def grader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FailingGrader:
    monkeypatch.delenv("FC_API_URL", raising=False)
    monkeypatch.setenv("FC_API_KEY", "fc_test_key")
    monkeypatch.chdir(tmp_path)
    return FailingGrader(monkeypatch)


def _submit(grader: FailingGrader, trial: Path, *args: str) -> int:
    transport = httpx.MockTransport(grader)
    return main(["submit", str(trial), *args], transport=transport, upload_transport=transport)


def test_a_held_result_is_submitted_once_and_explained(
    grader: FailingGrader, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    trial = _trial(tmp_path / "trial", NEW)
    assert _submit(grader, trial) == 1
    printed = capsys.readouterr().out
    assert "UNDER REVIEW | score=n/a" in printed and "not a verdict on the layout" in printed
    assert "FAIL" not in printed
    verdict = json.loads((trial / "verifier" / "fc-verdict.json").read_text())
    assert verdict["under_review"] is True and verdict["score"] is None
    assert not (trial / "verifier" / "reward.txt").exists()
    assert grader.uploads == 1
    assert main(["status", verdict["submission_id"]], transport=httpx.MockTransport(grader)) == 0
    assert "Under review: Standard Machines is checking" in capsys.readouterr().out


def test_submitting_a_held_layout_again_needs_its_flag(
    grader: FailingGrader, tmp_path: Path
) -> None:
    trial = _trial(tmp_path / "trial", NEW)
    for args, uploads in (((), 1), ((), 1), (("--resubmit",), 2)):
        assert _submit(grader, trial, *args) == 1
        assert grader.uploads == uploads


@pytest.mark.parametrize("flag", [False, None, "true"])
def test_an_infrastructure_error_is_reported_and_never_submitted_again_by_itself(
    grader: FailingGrader, tmp_path: Path, capsys: pytest.CaptureFixture[str], flag: Any
) -> None:
    grader.under_review = flag
    trial = _trial(tmp_path / "trial", NEW)
    for args, uploads in (((), 1), ((), 1), (("--resubmit",), 2), ((), 2)):
        assert _submit(grader, trial, *args) == 1
        assert grader.uploads == uploads
        printed = capsys.readouterr().out
        assert "FAIL (infra_error)" in printed and "| id=sub_" in printed
        assert "add --resubmit. That uses another try" in printed
    assert "under_review" not in json.loads((trial / "verifier" / "fc-verdict.json").read_text())


@pytest.mark.parametrize(("status", "uploads"), [(500, 1), (503, 1), (401, 1), (403, 1), (404, 2)])
def test_only_a_missing_submission_is_replaced(
    grader: FailingGrader,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    status: int,
    uploads: int,
) -> None:
    trial = _trial(tmp_path / "trial", NEW)
    assert _submit(grader, trial) == 1
    capsys.readouterr()
    grader.status_check = status
    # The second submission is held too. Its result comes back without another status check.
    assert _submit(grader, trial) == 1
    assert grader.uploads == uploads
    printed = capsys.readouterr()
    assert ("nothing was uploaded" in printed.err) is (status != 404)


def test_a_held_result_sets_an_older_receipt_aside(
    grader: FailingGrader, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trial = _trial(tmp_path / "trial", NEW)
    passing = httpx.MockTransport(Graders(monkeypatch))
    assert main(["submit", str(trial)], transport=passing, upload_transport=passing) == 0
    verifier = trial / "verifier"
    receipt = (verifier / "receipt.json").read_bytes()
    monkeypatch.setattr("frontierchip.cli.PINNED_VERIFYING_KEYS", (grader.key,))
    assert _submit(grader, trial) == 1
    assert not (verifier / "receipt.json").exists() and not (verifier / "reward.txt").exists()
    (kept,) = verifier.glob("receipt.json.*.superseded")
    assert kept.read_bytes() == receipt


def test_an_infrastructure_error_says_that_it_counts_and_can_be_cleared(
    grader: FailingGrader, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    grader.under_review = False
    assert _submit(grader, _trial(tmp_path / "trial", NEW)) == 1
    printed = capsys.readouterr().out
    assert "counts as an attempt at the task" in printed and "send us the submission ID" in printed
    assert "you can ask us once to clear such an attempt, whatever the cause" in printed
    assert "We don't share the cause. Ask before you certify the run." in printed
    assert "Under review" not in printed


def test_a_held_result_sets_a_receipt_in_the_output_folder_aside(
    grader: FailingGrader, tmp_path: Path
) -> None:
    trial, out = _trial(tmp_path / "trial", NEW), tmp_path / "receipts"
    out.mkdir()
    old = out / f"{TASK}.receipt.json"
    old.write_text('{"payload": "older"}')
    assert _submit(grader, trial, "--out-dir", str(out)) == 1
    assert not old.exists()
    (kept,) = out.glob(f"{TASK}.receipt.json.*.superseded")
    assert kept.read_text() == '{"payload": "older"}'


def test_the_end_of_the_wait_is_not_the_end_of_the_grade(
    grader: FailingGrader, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    grader.running = True
    trial = _trial(tmp_path / "trial", NEW)
    assert _submit(grader, trial, "--timeout", "0") == 1
    assert "Only the wait ended: grading continues" in capsys.readouterr().err
    # The same command resumes the wait and uploads nothing.
    grader.running = False
    assert _submit(grader, trial) == 1
    assert grader.uploads == 1


def test_the_default_wait_outlasts_the_longest_grade() -> None:
    assert build_parser().parse_args(["submit", "x"]).timeout == 25_200
