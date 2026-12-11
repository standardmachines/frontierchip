"""Read back DEF geometry and independently audit all PG terminal paths and unoccupied rows."""

import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from sources import DBU, HX, HY, SITE, SX, SY, parse, sha


def section(text: str, name: str) -> tuple[int, str]:
    match = re.search(r"(?ms)^" + name + r" (\d+) ;\n(.*?)^END " + name + r"$", text)
    return int(match[1]), match[2]


def separated(a: tuple, b: tuple) -> bool:
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def intervals(items: list) -> list:
    merged = []
    for lo, hi in sorted(items):
        if not merged or merged[-1][1] < lo:
            merged.append((lo, hi))
        else:
            merged[-1] = merged[-1][0], max(hi, merged[-1][1])
    return merged


def verify(root: Path, geometry: Path) -> dict:
    d = parse(root)
    text = geometry.read_text()
    assert "DESIGN ChipTop ;" in text and f"UNITS DISTANCE MICRONS {DBU} ;" in text
    assert f"DIEAREA ( 0 0 ) ( {d.side} {d.side} ) ;" in text
    assert "\nNETS " not in text and "+ PLACED" not in text
    cs, components = section(text, "COMPONENTS")
    hard, halo = {}, {}
    for name, master, x, y, hx, hy, hxx, hyy in re.findall(
        r"^- (\S+) (\w+) \+ FIXED \( (\d+) (\d+) \) N \+ HALO (\d+) (\d+) (\d+) (\d+) ;$",
        components,
        re.M,
    ):
        name = name.replace(r"\[", "[").replace(r"\]", "]")
        assert name not in hard and d.macros[name] == master
        assert tuple(map(int, (hx, hy, hxx, hyy))) == (HX, HY, HX, HY)
        w, h = d.sizes[master]
        x, y = int(x), int(y)
        assert x % SX == 0 and y % SY == 0
        hard[name] = (x, y, x + w, y + h)
        halo[name] = (x - HX, y - HY, x + w + HX, y + h + HY)
        assert min(halo[name]) >= DBU and max(halo[name]) <= d.side - DBU
    assert len(hard) == cs == len(d.macros) and set(hard) == set(d.macros)
    assert all(separated(a, b) for a, b in combinations(halo.values(), 2))
    pst, pins = section(text, "PINS")
    pads = {}
    for line in pins.splitlines():
        m = re.fullmatch(
            r"- (\S+) \+ NET (\S+)( \+ SPECIAL)? \+ DIRECTION (\w+) \+ USE (\w+)"
            r" \+ LAYER metal(\d+) \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)"
            r" \+ FIXED \( (\d+) (\d+) \) N ;",
            line,
        )
        assert m and m[1] == m[2] and m[1] not in pads
        name, special, direct, use, layer = m[1], m[3], m[4], m[5], int(m[6])
        left, bot, right, top, x, y = map(int, m.groups()[6:])
        box = (left + x, bot + y, right + x, top + y)
        assert (
            min(box) >= 0 and max(box) <= d.side and box[0] < box[2] and box[1] < box[3]
        )
        if use == "SIGNAL":
            assert not special and direct == d.pins[name]
            if x in (0, d.side):
                assert layer == 5 and (y - 140) % 560 == 0 and box[3] - box[1] == 280
            else:
                assert (
                    y in (0, d.side)
                    and layer == 6
                    and (x - 190) % 560 == 0
                    and box[2] - box[0] == 280
                )
        else:
            assert (
                special
                and name in ("VDD", "VSS")
                and use == {"VDD": "POWER", "VSS": "GROUND"}[name]
            )
            assert direct == "INOUT" and layer == 7 and box[0] == 0
        pads[name] = layer, box
    assert len(pads) == pst == 365 and set(pads) == set(d.pins) | {"VDD", "VSS"}
    assert all(
        a[0] != b[0] or separated(a[1], b[1]) for a, b in combinations(pads.values(), 2)
    )

    rows = defaultdict(list)
    expected_rails = defaultdict(list)
    left = (DBU + SX - 1) // SX * SX
    right = (d.side - DBU) // SX * SX
    bot = (DBU + SY - 1) // SY * SY
    top = (d.side - DBU) // SY * SY
    nr = 0
    for _name, site, x, y, orient, count, step in re.findall(
        r"^ROW (\w+) (\w+) (\d+) (\d+) (N|FS) DO (\d+) BY 1 STEP (\d+) 0 ;$", text, re.M
    ):
        x, y, count, step = map(int, (x, y, count, step))
        xx = x + count * step
        assert site == SITE and step == SX and x % SX == 0 and y % SY == 0
        assert left <= x < xx <= right and bot <= y and y + SY <= top
        assert orient == ("N" if ((y - bot) // SY) % 2 == 0 else "FS")
        rows[y].append((x, xx))
        nr += 1
        bottom_net, top_net = ("VSS", "VDD") if orient == "N" else ("VDD", "VSS")
        expected_rails[bottom_net, y].append((x, xx))
        expected_rails[top_net, y + SY].append((x, xx))
    assert len(set(re.findall(r"^ROW (\w+)", text, re.M))) == nr
    assert set(rows) == set(range(bot, top, SY))
    sites = 0
    for y, occupied in rows.items():
        assert sum(b - a for a, b in occupied) == sum(
            b - a for a, b in intervals(occupied)
        )
        forbid = intervals(
            (max(left, left_edge // SX * SX), min(right, (rr + SX - 1) // SX * SX))
            for left_edge, b, rr, t in halo.values()
            if b < y + SY and y < t
        )
        available = intervals(occupied)
        assert intervals(available + forbid) == [(left, right)]
        assert not any(a < d and c < b for a, b in available for c, d in forbid)
        sites += sum(b - a for a, b in occupied) // SX
    tracklines = re.findall(
        r"^TRACKS ([XY]) (\d+) DO (\d+) STEP (\d+) LAYER (metal\d+) ;$", text, re.M
    )
    assert {(a, int(o), int(p), layer) for a, o, c, p, layer in tracklines} == set(
        d.tracks
    )
    assert all(
        0 <= d.side - int(o) - (int(c) - 1) * int(p) < int(p)
        for a, o, c, p, layer in tracklines
    )

    num_nets, netbody = section(text, "SPECIALNETS")
    assert num_nets == 2
    nets = {}
    for block in netbody.strip().split("\n- "):
        lines = block.removeprefix("- ").splitlines()
        header = re.fullmatch(
            r"(VDD|VSS) \( PIN (\w+) \) \( \* (\w+) \) \+ USE (POWER|GROUND)", lines[0]
        )
        assert header and header[1] == header[2] == header[3]
        rail = header[1]
        assert header[4] == {"VDD": "POWER", "VSS": "GROUND"}[rail]
        wire = defaultdict(list)
        via = defaultdict(set)
        assert lines[1].startswith("  + FIXED ") and all(
            i.startswith("    NEW ") for i in lines[2:]
        )
        for entry in lines[1:]:
            route = (
                entry.strip()
                .removeprefix("+ FIXED ")
                .removeprefix("NEW ")
                .removesuffix(" ;")
            )
            g = re.fullmatch(
                r"metal(\d+) (\d+) \+ SHAPE (FOLLOWPIN|STRIPE)"
                r" \( (\d+) (\d+) 0 \) \( (\d+) (\d+) 0 \)",
                route,
            )
            if g:
                layer, width = int(g[1]), int(g[2])
                x, y, xx, yy = map(int, g.groups()[3:])
                assert width == {1: 340, 4: 960, 5: 1860, 7: 2800}[layer]
                assert g[3] == ("FOLLOWPIN" if layer == 1 else "STRIPE")
                assert (layer == 4 and y < yy and x == xx) or (
                    layer in (1, 5, 7) and x < xx and y == yy
                )
                wire[layer].append((x, y, xx, yy))
                continue
            g = re.fullmatch(
                r"metal(\d+) 0 \+ SHAPE STRIPE \( (\d+) (\d+) \) via(\d+)_0", route
            )
            assert g and g[1] == g[4]
            layer, x, y = map(int, g.groups()[:3])
            assert (x, y) not in via[layer]
            via[layer].add((x, y))
        nets[rail] = (wire, via)
    assert set(nets) == {"VDD", "VSS"}

    tech = (root / "technology/tech.lef").read_text()
    for index in range(1, 7):
        rule = re.search(
            r"(?ms)^VIA via"
            + str(index)
            + r"_0 DEFAULT\n(.*?)^END via"
            + str(index)
            + r"_0$",
            tech,
        )[1]
        assert set(re.findall(r"LAYER (\w+) ;", rule)) == {
            "via" + str(index),
            "metal" + str(index),
            "metal" + str(index + 1),
        }
    results = {}
    for rail, (wire, via) in nets.items():
        trunks = {x: (y, yy) for x, y, _, yy in wire[4]}
        straps = {y: (x, xx) for x, y, xx, _ in wire[5]}
        assert len(trunks) == len(wire[4]) == 16 and len(straps) == len(wire[5]) == 18
        assert all(
            x + 480 < r[0] or x - 480 > r[2] for x in trunks for r in hard.values()
        )
        assert via[1] == via[2] == via[3]
        expected_rows = {
            (x, y, xx, y)
            for (name, y), rr in expected_rails.items()
            if name == rail
            for x, xx in intervals(rr)
        }
        assert set(wire[1]) == expected_rows and len(wire[1]) == len(expected_rows)
        expected_stacks = set()
        for x, y, xx, _ in wire[1]:
            taps = {
                (t, y)
                for t, (lo, hi) in trunks.items()
                if x + 140 <= t <= xx - 140 and lo <= y <= hi
            }
            assert taps
            expected_stacks.update(taps)
        assert via[1] == expected_stacks
        trunk_to_strap = {
            (x, y)
            for x, (lo, hi) in trunks.items()
            for y, (left_edge, r) in straps.items()
            if lo <= y <= hi and left_edge <= x <= r
        }
        assert len(trunk_to_strap) == 16 * 18
        macro_taps = set()
        for name, (x, y, _right, _top) in hard.items():
            for left_edge, b, r, t in d.contacts[d.macros[name], rail]:
                cx = x + (left_edge + r) // 2
                assert cx - 140 >= x + left_edge and cx + 140 <= x + r
                matching = [
                    (cx, sy)
                    for sy, (a, z) in straps.items()
                    if a + 140 <= cx <= z - 140 and y + b + 140 <= sy <= y + t - 140
                ]
                assert len(matching) == 1 and matching[0] not in macro_taps
                macro_taps.add(matching[0])
        assert via[4] == macro_taps | trunk_to_strap
        assert len(wire[7]) == len(via[5]) == 1 and via[5] == via[6]
        px, py = next(iter(via[5]))
        x, y, xx, yy = wire[7][0]
        pinlayer, bounds = pads[rail]
        assert (
            y == yy == py
            and x == bounds[0] == 0
            and x <= px - 400 < px + 400 <= xx
            and bounds[1] < y < bounds[3]
        )
        assert (px, py) in trunk_to_strap
        for s_y, (x1, x2) in straps.items():
            sbox = (x1, s_y - 930, x2, s_y + 930)
            assert all(
                layer != 5 or separated(box, sbox) for layer, box in pads.values()
            )
        results[rail] = {
            "M1_row_rail_segments": len(wire[1]),
            "M1_to_M4_stacks": len(via[1]),
            "M4_trunks": len(trunks),
            "M5_straps": len(straps),
            "M4_macro_fingers_contacted": len(macro_taps),
            "sram_instances_connected": len(hard),
            "M7_external_supply_pins_connected": 1,
            "M4_trunk_to_M5_strap_contacts": len(trunk_to_strap),
            "total_vias": sum(map(len, via.values())),
        }
    # Each layer's two polarity families have parallel axes with ample lateral spacing.
    for layer, axis, clear in (
        (1, 1, 340 + 130),
        (4, 0, 960 + 540),
        (5, 1, 1860 + 1800),
        (7, 1, 2800 + 1800),
    ):
        a = sorted({seg[axis] for seg in nets["VDD"][0][layer]})
        b = sorted({seg[axis] for seg in nets["VSS"][0][layer]})
        from bisect import bisect_left

        assert all(
            all(
                abs(v - w) >= clear
                for w in b[max(0, bisect_left(b, v) - 1) : bisect_left(b, v) + 1]
            )
            for v in a
        )
    for level in range(1, 7):
        assert nets["VDD"][1][level].isdisjoint(nets["VSS"][1][level])
    area = sites * SX * SY
    return {
        "top": "ChipTop",
        "dbu_per_um": DBU,
        "die_um": [0, 0, d.side / DBU, d.side / DBU],
        "row_extent_um": [v / DBU for v in (left, bot, right, top)],
        "site_um": [SX / DBU, SY / DBU],
        "fixed_macro_orientation": "N",
        "halo_um": [HX / DBU, HY / DBU],
        "sram_master_counts": dict(Counter(d.macros.values())),
        "sram_dimensions_um": {
            m: [v / DBU for v in d.sizes[m]] for m in set(d.macros.values())
        },
        "fixed_macros": len(hard),
        "fixed_signal_pins": len(d.pins),
        "fixed_signal_pin_directions": dict(Counter(d.pins.values())),
        "fixed_supply_pins": 2,
        "standard_cell_instances_in_mapped_verilog": sum(d.hist.values()) - len(hard),
        "standard_cell_locations_in_def": 0,
        "rows_after_sram_halo_cut": nr,
        "distinct_row_levels": len(rows),
        "track_patterns": len(tracklines),
        "available_sites": sites,
        "placeable_row_area_um2": area / (DBU * DBU),
        "lef_standard_cell_area_um2": d.stdarea / (DBU * DBU),
        "lef_sram_area_um2": d.sramarea / (DBU * DBU),
        "theoretical_halo_area_um2": d.haloarea / (DBU * DBU),
        "standard_cell_row_utilization": d.stdarea / area,
        "power": results,
        "signal_route_count": 0,
        "geometry_manifest_sha256": sha(geometry),
        "scope": (
            "Geometric DEF readback. Every standard-cell row segment and every LEF M4 "
            "SRAM supply finger has a checked via-and-metal path to the correct M7 "
            "terminal. Combined with mapped.v by instance and pin identity. Electrical "
            "supply for standard cells uses wildcard terminal binding and followpin "
            "rails when placed. Native import, electrical signoff, detailed routing, "
            "IR/EM, functional evaluation and timing are unmeasured."
        ),
    }


if __name__ == "__main__":
    print(
        json.dumps(
            verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True
        )
    )
