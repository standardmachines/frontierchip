"""Read the emitted ChipTop inventory and the compatible Nangate45 LEF in DB units."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

DBU = 2000
SITE = "FreePDK45_38x28_10R_NP_162NW_34O"
SX, SY = 380, 2800
HX, HY = 44800, 30240
CAD_MAP = "f8a8296d215d341633aa74a3eb06fee8e73e855436da822b9de1775be880bac0"


def units(value: str) -> int:
    value = Decimal(value) * DBU
    assert value == int(value), value
    return int(value)


def sha(path: Path) -> str:
    with path.open("rb") as fh:
        import hashlib

        return hashlib.file_digest(fh, "sha256").hexdigest()


def lef_block(text: str, keyword: str, name: str) -> str:
    return re.search(
        r"(?ms)^\s*"
        + keyword
        + " "
        + re.escape(name)
        + r"\s*\n(.*?)^\s*END "
        + re.escape(name)
        + r"\s*$",
        text,
    )[1]


def escaped(instance: str) -> str:
    return instance.replace("[", r"\[").replace("]", r"\]")


@dataclass
class Inputs:
    sizes: dict
    contacts: dict
    macros: dict
    pins: dict
    hist: Counter
    side: int
    stdarea: int
    haloarea: int
    sramarea: int
    tracks: list


def parse(root: Path) -> Inputs:
    mapped = root / "mapped.v"
    stat = json.loads((root / "statistics.json").read_text())["modules"][r"\ChipTop"]
    receipt = json.loads((root / "mapped.json").read_text())
    for key, local in (
        ("mapped.v", "mapped.v"),
        ("macros.txt", "macro-instances.txt"),
        ("statistics.json", "statistics.json"),
    ):
        assert sha(root / local) == receipt["outputs_sha256"][key]
    assert sha(mapped) == CAD_MAP
    hist = Counter()
    names = {}
    pins = {}
    text = mapped.read_bytes()
    assert re.findall(rb"^module (\w+)\(", text, re.M) == [b"ChipTop"]
    for match in re.finditer(rb"^  (\w+) (\S+) +\($", text, re.M):
        master = match[1].decode()
        hist[master] += 1
        if master in receipt["physical_memories"]:
            name = match[2].decode().removeprefix("\\")
            assert name not in names
            names[name] = master
    assert hist == stat["num_cells_by_type"]
    assert len(names) == 261 and sum(hist.values()) == 638468
    assert Counter(names.values()) == receipt["physical_memories"]
    raw_list = (root / "macro-instances.txt").read_text().splitlines()
    assert len(raw_list) == len(set(raw_list)) == 261
    assert set(raw_list) == {"ChipTop/" + n for n in names}
    for mode, hi, lo, name in re.findall(
        rb"^  (input|output|inout) (?:\[(\d+):(\d+)\] )?(\w+);", text, re.M
    ):
        bus = range(min(int(hi), int(lo)), max(int(hi), int(lo)) + 1) if hi else [None]
        for bit in bus:
            pin = name.decode() if bit is None else f"{name.decode()}[{bit}]"
            assert pin not in pins
            pins[pin] = mode.decode().upper()
    assert len(pins) == stat["num_port_bits"] == 363
    assert set(pins) == set((root / "interface-pins.txt").read_text().splitlines())

    tech = (root / "technology/tech.lef").read_text()
    assert f"DATABASE MICRONS {DBU} ;" in tech
    assert "MANUFACTURINGGRID 0.0050 ;" in tech
    assert "SIZE 0.19 BY 1.4 ;" in lef_block(tech, "SITE", SITE)
    cells = (root / "technology/cells.lef").read_text()
    sizes, contacts = {}, {}
    for master in hist:
        block = (
            "MACRO " + master + "\n" + lef_block(cells, "MACRO", master)
            if master not in receipt["physical_memories"]
            else (root / "sram" / (master + ".lef")).read_text()
        )
        sizes[master] = tuple(
            map(units, re.search(r"SIZE (\S+) BY (\S+) ;", block).groups())
        )
        for rail, use in (("VDD", "POWER"), ("VSS", "GROUND")):
            terminal = lef_block(block, "PIN", rail)
            assert f"USE {use} ;" in terminal
            if master in receipt["physical_memories"]:
                assert "CLASS BLOCK ;" in block
                assert re.findall(r"LAYER (\w+) ;", terminal) == ["metal4"]
                contacts[master, rail] = [
                    tuple(map(units, r))
                    for r in re.findall(r"RECT (\S+) (\S+) (\S+) (\S+) ;", terminal)
                ]
                assert contacts[master, rail]
            else:
                assert "CLASS CORE" in block and "LAYER metal1 ;" in terminal
                width, height = sizes[master]
                assert height == SY and width % SX == 0
                rects = [
                    tuple(map(units, r))
                    for r in re.findall(r"RECT (\S+) (\S+) (\S+) (\S+) ;", terminal)
                ]
                y = SY if rail == "VDD" else 0
                assert any(
                    x1 == 0 and x2 == width and y1 <= y <= y2
                    for x1, y1, x2, y2 in rects
                )
    sramarea = sum(sizes[m][0] * sizes[m][1] for m in names.values())
    haloarea = sum(
        (sizes[m][0] + 2 * HX) * (sizes[m][1] + 2 * HY) for m in names.values()
    )
    stdarea = sum(
        n * sizes[m][0] * sizes[m][1]
        for m, n in hist.items()
        if m not in receipt["physical_memories"]
    )
    # The stock MF19 seed rule uses its LEF keepouts, 30% standard-cell density,
    # 1 um per boundary, then rounds the square side up to a 30 um multiple.
    length = (Decimal(haloarea) + Decimal(stdarea) / Decimal(".30")).sqrt() + 2 * DBU
    import math

    side = math.ceil(length / (30 * DBU)) * 30 * DBU
    tracks = []
    for layer, ox, px, oy, py in re.findall(
        r"make_tracks (\w+) -x_offset (\S+) -x_pitch (\S+) -y_offset (\S+) -y_pitch (\S+)",
        (root / "technology/make_tracks.tcl").read_text(),
    ):
        tracks += [
            ("X", units(ox), units(px), layer),
            ("Y", units(oy), units(py), layer),
        ]
    assert len(tracks) == 20
    return Inputs(
        sizes, contacts, names, pins, hist, side, stdarea, haloarea, sramarea, tracks
    )
