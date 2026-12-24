"""The CLI must expect exactly the tasks that this release publishes."""

from __future__ import annotations

import json
from pathlib import Path

from frontierchip.contract import OBJECTIVES, PUBLIC_TASK_COUNTS, minor_version

PD = Path(__file__).resolve().parents[2] / "pd"


def test_public_task_count_matches_the_index() -> None:
    index = json.loads((PD / "index.json").read_text(encoding="utf-8"))
    release = (PD / "RELEASE").read_text(encoding="utf-8").strip()
    assert PUBLIC_TASK_COUNTS[minor_version(release)] == len(index["tasks"])
    assert len(index["tasks"]) == len(OBJECTIVES) * len(index["blocks"])
