"""Resolve an issued movable-macro floorplan before either tool begins standard-cell placement."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from asap7_geometry import digest, same_geometry, signal_geometry

# ORFS bc334a4 flow/platforms/asap7/fastroute.tcl
PLATFORM_FASTROUTE = "0513fb0efd632b4bc3c16882b09d64ce227e48f4bc71486f4d05aec62fe7b0e1"


@dataclass(frozen=True)
class MacroInputs:
    overlay: Path
    projection: str | None
    pdn: Path
    fastroute: Path | None
    instances: tuple[str, ...]


def select(
    paths: list[Path], root: Path, choice: str | None, preferred: list[Path], kind: str
) -> Path:
    options = (
        preferred
        if choice is None
        else [p for p in paths if p.relative_to(root).as_posix() == choice]
    )
    if len(options) != 1:
        raise ValueError(f"select exactly one issued {kind}")
    return options[0]


def floorplan(
    root: Path,
    seed: Path,
    policies: list[Path],
    layouts: list[Path],
    technology: list[Path],
    macro_lefs: tuple[Path, ...],
    overlay: str | None,
    pdn: str | None,
) -> MacroInputs:
    if len(policies) != 1:
        raise ValueError("expected one issued movable-macro policy")
    policy = json.loads(policies[0].read_bytes())
    names = policy.get("movable_macros")
    if (
        not isinstance(names, list)
        or not names
        or any(not isinstance(n, str) or not n for n in names)
        or len(names) != len(set(names))
    ):
        raise ValueError("invalid issued movable-macro names")
    defs = [p for p in layouts if p.suffix == ".def"]
    key = seed.relative_to(root).as_posix()
    exports = policy.get("def_exports", {})
    record = exports.get(key) if isinstance(exports, dict) else None
    if not isinstance(record, dict) or record.get("odb_sha256") != digest(seed):
        raise ValueError("the selected ODB lacks a matching native DEF export receipt")
    canonical = select(defs, root, record.get("def"), [], "native geometry DEF")
    if record.get("def_sha256") != digest(canonical):
        raise ValueError("the native DEF export differs from the selected ODB receipt")
    geometry = select(defs, root, overlay, [canonical], "geometry DEF")
    source = canonical.read_text()
    if not re.search(r"(?m)^[ \t]*TRACKS\s+", source):
        raise ValueError("the native ODB export must include its routing tracks")
    projected = signal_geometry(source)
    if geometry != canonical and not same_geometry(projected, geometry.read_text()):
        raise ValueError(
            "the geometry overlay differs from the selected native ODB export"
        )
    projection = projected if geometry == canonical and projected != source else None
    tcl = [p for p in technology if p.suffix == ".tcl"]
    grid = select(
        tcl,
        root,
        pdn,
        [
            p
            for p in tcl
            if "pdn" in p.stem.lower() or p.stem.startswith("grid_strategy")
        ],
        "PDN Tcl",
    )
    fastroute = [p for p in tcl if p.name == "fastroute.tcl"]
    if len(fastroute) > 1:
        raise ValueError("ambiguous issued routing-layer defaults")
    if fastroute and digest(fastroute[0]) != PLATFORM_FASTROUTE:
        raise ValueError("issued routing layers differ from the ASAP7 platform")
    text = projected if geometry == canonical else geometry.read_text()
    for section in ("NETS", "SPECIALNETS"):
        original = re.search(
            rf"(?ms)^\s*{section}\s+\d+\s*;(.*?)^\s*END {section}\s*$", text
        )
        if original and re.search(
            r"\+\s+(?:ROUTED|FIXED|COVER|SHIELD|RECT|POLYGON)\b", original[1]
        ):
            raise ValueError(
                "the issued geometry DEF contains route shapes that the floorplan importer cannot import"
            )
    pins = re.search(r"(?ms)^\s*PINS\s+\d+\s*;(.*?)^\s*END PINS\s*$", text)
    if pins and any(
        re.search(r"\+\s+USE\s+(?:POWER|GROUND)\b", p)
        and re.search(r"\+\s+(?:LAYER|POLYGON)\b", p)
        for p in pins[1].split(";")
    ):
        raise ValueError(
            "use the issued signal geometry overlay and retain the supply contacts in the ODB"
        )
    masters = set()
    for lef in macro_lefs:
        masters.update(re.findall(r"(?m)^\s*MACRO\s+(\S+)\s*$", lef.read_text()))
    section = re.search(
        r"(?ms)^\s*COMPONENTS\s+\d+\s*;(.*?)^\s*END COMPONENTS\s*$", text
    )
    if not section:
        raise ValueError("the selected geometry DEF has no COMPONENTS section")
    placed = {}
    for item in section[1].split(";"):
        m = re.match(r"\s*-\s+(\S+)\s+(\S+)(.*)", item, re.S)
        if m and m[2] in masters:
            if m[1] in placed:
                raise ValueError("duplicate physical macro " + m[1])
            placed[m[1]] = bool(re.search(r"\+\s+(?:FIXED|COVER)\s+\(", m[3]))
    if not set(names) <= placed.keys() or any(
        not locked for name, locked in placed.items() if name not in names
    ):
        raise ValueError(
            "DEF unplaced macro names and the public movable policy disagree"
        )
    if any(placed[name] for name in names):
        raise ValueError("a movable macro is locked in the selected DEF overlay")
    return MacroInputs(
        geometry,
        projection,
        grid,
        fastroute[0] if fastroute else None,
        tuple(names),
    )
