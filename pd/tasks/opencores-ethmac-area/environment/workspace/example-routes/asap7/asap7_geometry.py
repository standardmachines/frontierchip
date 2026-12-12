"""Project an OpenROAD DEF export onto the geometry accepted by the floorplan importer floorplan reader."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from itertools import zip_longest
from pathlib import Path


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def section(text: str, name: str) -> re.Match | None:
    return re.search(
        rf"(?ms)^[ \t]*{name}[ \t]+(\d+)[ \t]*;(.*?)^[ \t]*END[ \t]+{name}[ \t]*$",
        text,
    )


def signal_geometry(text: str) -> str:
    """Remove fixed supply BPins and only their own top-level net references."""
    pins = section(text, "PINS")
    if not pins:
        return text
    rows = pins[2].split(";")
    if rows.pop().strip() or len(rows) != int(pins[1]):
        raise ValueError("inconsistent native PINS section")
    retained = []
    removed = {}
    for row in rows:
        head = re.match(r"\s*-\s+(\S+)\s+\+\s+NET\s+(\S+)", row)
        if not head:
            raise ValueError("invalid native pin declaration")
        if re.search(r"\+\s+USE\s+(?:POWER|GROUND)\b", row):
            if head[1] in removed or not re.search(r"\+\s+(?:FIXED|COVER)\s+\(", row):
                raise ValueError("expected unique fixed package supply contacts")
            removed[head[1]] = head[2]
        else:
            retained.append(row + ";")
    if not removed:
        return text
    new_pins = f"PINS {len(retained)} ;" + "".join(retained) + "\nEND PINS"
    result = text[: pins.start()] + new_pins + text[pins.end() :]
    reference = re.compile(r"\(\s*PIN\s+([^\s()]+)\s*\)")

    def clean(record: re.Match) -> str:
        net, body = record[1], record[0]
        return reference.sub(
            lambda ref: "" if removed.get(ref[1]) == net else ref[0], body
        )

    for name in ("NETS", "SPECIALNETS"):
        nets = section(result, name)
        if not nets:
            continue
        body = re.sub(r"(?m)^[ \t]*-[ \t]+(\S+)[^;]*;", clean, nets[2])
        result = result[: nets.start(2)] + body + result[nets.end(2) :]
    return result


def same_geometry(left: str, right: str) -> bool:
    """Compare native DEF tokens exactly, including rows, tracks, pin and macro poses."""
    if left == right:
        return True

    def tokens(text: str) -> Iterator[str]:
        return (match[0] for match in re.finditer(r"\S+", text))

    return all(a == b for a, b in zip_longest(tokens(left), tokens(right)))
