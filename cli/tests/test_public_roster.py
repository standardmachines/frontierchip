"""The CLI must expect exactly the tasks that this release publishes."""

from __future__ import annotations

import json
from pathlib import Path

from frontierchip.contract import (
    EDAP_ONLY_OBJECTIVES,
    PRIVATE_TASK_COUNTS,
    PUBLIC_TASK_COUNTS,
    RELEASE_ATTEMPTS_PER_TASK,
    RELEASE_OBJECTIVES,
    minor_version,
    release_spec,
)

PD = Path(__file__).resolve().parents[2] / "pd"


def test_public_task_count_matches_the_index() -> None:
    index = json.loads((PD / "index.json").read_text(encoding="utf-8"))
    release = (PD / "RELEASE").read_text(encoding="utf-8").strip()
    minor = minor_version(release)
    assert minor is not None
    assert PUBLIC_TASK_COUNTS[minor] == len(index["tasks"])
    assert len(index["tasks"]) == len(RELEASE_OBJECTIVES[minor]) * len(index["blocks"])


def test_v15_contract_spec_matches_edap_only_k2() -> None:
    spec = release_spec("1.5.0")
    assert spec is not None
    assert spec.public_task_count == 30
    assert spec.private_task_count == 30
    assert spec.objectives == EDAP_ONLY_OBJECTIVES == ("edap",)
    assert spec.attempts_per_task == 2
    assert spec.expected_public_attempts == 60
    assert spec.expected_private_attempts == 60
    assert spec.expected_public_attempts + spec.expected_private_attempts == 120
    assert PUBLIC_TASK_COUNTS["1.5"] == 30
    assert PRIVATE_TASK_COUNTS["1.5"] == 30
    assert RELEASE_OBJECTIVES["1.5"] == ("edap",)
    assert RELEASE_ATTEMPTS_PER_TASK["1.5"] == 2
