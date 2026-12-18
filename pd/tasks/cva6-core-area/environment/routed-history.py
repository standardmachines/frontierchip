#!/usr/bin/python3 -I
"""Copy only verified checkpoint history from the stopped agent into the exported artifact."""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import re
import shutil
import stat
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

"""Read the committed prefix of a frozen or writer-locked Harbor checkpoint store."""

import hashlib
import json
import os
import re
import stat
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO


class CheckpointStore:
    """The published pointer and independent receipt must agree before any selection."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.uid = directory.lstat().st_uid
        self.pointer = self._committed()

    def regular(self, name: str, maximum: int, *, allow_empty: bool = False) -> BinaryIO:
        path = self.directory / name
        info = path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != self.uid
            or info.st_mode & 0o022
            or info.st_nlink != 1
            or (info.st_size == 0 and not allow_empty)
            or info.st_size > maximum
        ):
            raise ValueError(f"invalid private checkpoint file {name}")
        return path.open("rb")

    def _record(self, name: str) -> bytes | None:
        try:
            with self.regular(name, 128) as stream:
                return stream.read()
        except FileNotFoundError:
            return None

    def _committed(self) -> tuple[int, str] | None:
        latest = self._record("latest")
        receipt = self._record("committed")
        if latest is None and receipt in (None, b"0\n"):
            # Zero is written before the first archive. An interrupted first upload
            # can leave only sequence one and a single, possibly torn journal row.
            if os.geteuid() in (0, self.uid):
                with os.scandir(self.directory) as items:
                    for item in items:
                        if item.name.endswith(".tar") and (not receipt or item.name != "1.tar"):
                            raise ValueError("orphan checkpoint archive without a commit")
            try:
                with self.regular("journal.jsonl", 16 << 20, allow_empty=True) as journal:
                    journal.readline()
                    if receipt is None or journal.read(1):
                        raise ValueError("orphan checkpoint journal without a commit")
            except FileNotFoundError:
                pass
            return None
        if not latest or latest != receipt:
            raise ValueError("checkpoint pointer and commit receipt disagree")
        match = re.fullmatch(rb"([1-9][0-9]{0,4}) ([0-9a-f]{64})\n", latest)
        if match is None or int(match[1]) > 50_000:
            raise ValueError("invalid checkpoint pointer")
        return int(match[1]), match[2].decode("ascii")

    def entries(self, *, microseconds: bool = False) -> Iterator[tuple[int, str, Decimal, bytes]]:
        """Stop at the committed row. A writer may have left a torn suffix."""
        if self.pointer is None:
            return
        previous = Decimal(0)
        with self.regular("journal.jsonl", 16 << 20) as journal:
            for sequence, line in enumerate(journal, 1):
                row = json.loads(line, parse_float=Decimal)
                if (
                    not line.endswith(b"\n")
                    or not isinstance(row, dict)
                    or row.keys() != {"sequence", "epoch", "sha256"}
                    or type(row["sequence"]) is not int
                    or row["sequence"] != sequence
                    or not isinstance(row["sha256"], str)
                    or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
                    or type(row["epoch"]) not in (int, Decimal)
                    or not previous <= row["epoch"] <= 253402300799
                ):
                    raise ValueError("invalid committed checkpoint journal")
                previous = Decimal(row["epoch"])
                if microseconds and previous * 1_000_000 != int(previous * 1_000_000):
                    raise ValueError("invalid checkpoint journal clock")
                if sequence == self.pointer[0] and row["sha256"] != self.pointer[1]:
                    raise ValueError("checkpoint pointer differs from the journal")
                yield sequence, row["sha256"], previous, line
                if sequence == self.pointer[0]:
                    return
        raise ValueError("checkpoint pointer has no journal entry")

    def select(self, deadline: Decimal | None) -> tuple[int, str] | None:
        selected = None
        for sequence, digest, epoch, _ in self.entries():
            if deadline is None or epoch <= deadline:
                selected = (sequence, digest)
        return selected

    def verify(self, pointer: tuple[int, str], bound: int) -> None:
        sequence, digest = pointer
        with self.regular(f"{sequence}.tar", bound) as archive:
            observed = hashlib.sha256()
            for chunk in iter(lambda: archive.read(1 << 20), b""):
                observed.update(chunk)
        if observed.hexdigest() != digest:
            raise ValueError(f"checkpoint {sequence} no longer matches its digest")


_DEADLINE_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")


def parse_deadline_epoch(raw: str | None) -> Decimal | None:
    """Parse optional HARBOR_AGENT_DEADLINE_EPOCH; reject malformed non-empty values."""
    if raw is None or raw == "":
        return None
    if _DEADLINE_RE.fullmatch(raw) is None:
        raise ValueError("HARBOR_AGENT_DEADLINE_EPOCH must be a non-negative decimal epoch")
    value = Decimal(raw)
    if value > 253_402_300_799:
        raise ValueError("HARBOR_AGENT_DEADLINE_EPOCH exceeds the supported range")
    return value


def collect_history(
    store: Path,
    collected: Path,
    destination: Path,
    *,
    archive_bound: int,
    store_bound: int,
    custodian_uid: int,
    deadline_epoch: Decimal | float | None = None,
) -> None:
    """Require a verified terminal choice even when earlier archive bytes are lost."""
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(mode=0o700)
    custody = store.lstat()
    if (
        not stat.S_ISDIR(custody.st_mode)
        or custody.st_uid != custodian_uid
        or custody.st_mode & 0o022
    ):
        raise ValueError("checkpoint store lacks exclusive writer custody")
    state = CheckpointStore(store)
    selected = state.select(None if deadline_epoch is None else Decimal(str(deadline_epoch)))
    sentinel = json.loads((collected / "collected.json").read_bytes())
    expected = None if selected is None else {"sequence": selected[0], "sha256": selected[1]}
    total = sentinel["tar_bytes"]
    if sentinel["checkpoint"] != expected or (selected is None and total):
        raise ValueError("terminal handoff disagrees with the eligible checkpoint")
    count = 0 if selected is None else selected[0]
    staging = Path(tempfile.mkdtemp(prefix=".routed-history-", dir=destination.parent))
    try:
        with (staging / "journal.jsonl").open("xb") as out:
            for sequence, digest, _, line in state.entries():
                if sequence > count:
                    break
                name = f"{sequence}.tar"
                try:
                    with (
                        state.regular(name, archive_bound) as source,
                        (staging / name).open("xb") as target,
                    ):
                        total += os.fstat(source.fileno()).st_size + len(line)
                        if total > store_bound:
                            raise ValueError("checkpoint history exceeds transfer budget")
                        observed = hashlib.sha256()
                        for chunk in iter(lambda: source.read(1 << 20), b""):
                            observed.update(chunk)
                            target.write(chunk)
                    if observed.hexdigest() != digest:
                        raise ValueError("checkpoint archive and journal disagree")
                except (ValueError, FileNotFoundError) as exc:
                    if sequence == count:
                        raise
                    print(f"intermediate checkpoints unavailable: {exc}", file=sys.stderr)
                    return
                out.write(line)
        seal(staging, count)
        os.replace(staging, destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def seal(directory: Path, count: int) -> None:
    """Bind the complete collected journal to the private writer's acceptance clock."""
    with (directory / "journal.jsonl").open("rb") as journal:
        digest = hashlib.sha256()
        for chunk in iter(lambda: journal.read(1 << 20), b""):
            digest.update(chunk)
    record = {
        "schema_version": 1,
        "time_source": "collector-accepted-v1",
        "count": count,
        "journal_sha256": digest.hexdigest(),
    }
    (directory / "acceptance.json").write_text(json.dumps(record) + "\n", encoding="ascii")


if __name__ == "__main__":
    collect_history(
        Path("/var/lib/checkpoints"),
        Path("/var/lib/handoff"),
        Path("/var/lib/routed-checkpoints"),
        custodian_uid=pwd.getpwnam("routed-custodian").pw_uid,
        archive_bound=int(sys.argv[1]),
        store_bound=int(sys.argv[2]),
        deadline_epoch=parse_deadline_epoch(os.environ.get("HARBOR_AGENT_DEADLINE_EPOCH")),
    )
