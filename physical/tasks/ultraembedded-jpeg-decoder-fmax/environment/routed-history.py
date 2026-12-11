#!/usr/bin/python3 -I
"""Copy only verified checkpoint history from the stopped agent into the exported artifact."""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from typing import BinaryIO


class InvalidHistory(ValueError):
    """The retained history does not describe a complete protected checkpoint stream."""


def regular(path: Path, maximum: int) -> BinaryIO:
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise InvalidHistory("missing checkpoint record") from exc
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= maximum:
        raise InvalidHistory("invalid checkpoint record")
    return path.open("rb")


def collect_history(
    store: Path,
    collected: Path,
    destination: Path,
    *,
    archive_bound: int,
    store_bound: int,
    custodian_uid: int,
) -> None:
    """A damaged history cannot turn a valid terminal handoff into a transfer failure."""
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(mode=0o700)
    sentinel = json.loads((collected / "collected.json").read_bytes())
    expected = sentinel["checkpoint"]
    staging = Path(tempfile.mkdtemp(prefix=".routed-history-", dir=destination.parent))
    try:
        custody = store.lstat()
        if (
            not stat.S_ISDIR(custody.st_mode)
            or custody.st_uid != custodian_uid
            or custody.st_mode & 0o022
        ):
            raise InvalidHistory("checkpoint store lacks exclusive writer custody")
        if expected is None:
            if sentinel["tar_bytes"] or (store / "latest").exists():
                raise InvalidHistory("empty terminal checkpoint disagrees with custody store")
            (staging / "journal.jsonl").touch()
            seal(staging, 0)
            os.replace(staging, destination)
            return
        if not isinstance(expected, dict):
            raise InvalidHistory("no valid terminal checkpoint")
        total = sentinel["tar_bytes"]
        previous_epoch = 0
        seen = 0
        last_digest = None
        with (
            regular(store / "journal.jsonl", 16 << 20) as journal,
            (staging / "journal.jsonl").open("wb") as out,
        ):
            for line in journal:
                try:
                    row = json.loads(line)
                except (ValueError, RecursionError) as exc:
                    raise InvalidHistory("invalid checkpoint journal") from exc
                seen += 1
                if (
                    not isinstance(row, dict)
                    or type(row.get("sequence")) is not int
                    or row["sequence"] != seen
                    or seen > 50_000
                    or type(row.get("epoch")) not in (int, float)
                    or not previous_epoch <= row["epoch"] <= 253_402_300_799
                ):
                    raise InvalidHistory("invalid checkpoint sequence or time")
                previous_epoch = row["epoch"]
                name = f"{seen}.tar"
                with (
                    regular(store / name, archive_bound) as source,
                    (staging / name).open("xb") as target,
                ):
                    total += os.fstat(source.fileno()).st_size + len(line)
                    if total > store_bound:
                        raise InvalidHistory("checkpoint history exceeds transfer budget")
                    digest = hashlib.sha256()
                    for chunk in iter(lambda: source.read(1 << 20), b""):
                        digest.update(chunk)
                        target.write(chunk)
                last_digest = digest.hexdigest()
                if last_digest != row.get("sha256"):
                    raise InvalidHistory("checkpoint archive and journal disagree")
                # Transport only the declared fields of a verified checkpoint.
                out.write(
                    (
                        json.dumps(
                            {"sequence": seen, "epoch": previous_epoch, "sha256": last_digest}
                        )
                        + "\n"
                    ).encode()
                )
                if seen == expected["sequence"]:
                    break
        if seen != expected["sequence"] or last_digest != expected["sha256"]:
            raise InvalidHistory("checkpoint history and terminal handoff disagree")
        seal(staging, seen)
        os.replace(staging, destination)
    except InvalidHistory as exc:
        print(f"intermediate checkpoints unavailable: {exc}", file=sys.stderr)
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
    )
