"""Generate source-defined fixed macro/pin geometry and its two prerouted supply nets."""

import sys
from collections import defaultdict
from pathlib import Path

from sources import DBU, HX, HY, SITE, SX, SY, Inputs, escaped, parse

RAILS = (("VSS", "GROUND"), ("VDD", "POWER"))
COLS = 15


def ceildiv(a: int, b: int) -> int:
    return -(-a // b)


def merged(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    output = []
    for left, right in sorted(intervals):
        if not output or left > output[-1][1]:
            output.append((left, right))
        else:
            output[-1] = output[-1][0], max(right, output[-1][1])
    return output


def centers(source: Inputs) -> dict:
    # Lexical instance order is independent of connectivity, timing, and placement results.
    shelves = ceildiv(len(source.macros), COLS)
    poses = {}
    for i, (name, master) in enumerate(sorted(source.macros.items())):
        shelf, col = divmod(i, COLS)
        w, h = source.sizes[master]
        cx = source.side * (2 * col + 1) // (2 * COLS)
        cy = source.side * (2 * shelf + 1) // (2 * shelves)
        x, y = (cx - w // 2) // SX * SX, (cy - h // 2) // SY * SY
        poses[name] = (master, x, y, x + w, y + h, shelf)
    return poses


def legal_rows(die: int, poses: dict) -> list:
    left = ceildiv(DBU, SX) * SX
    right = (die - DBU) // SX * SX
    bottom = ceildiv(DBU, SY) * SY
    top = (die - DBU) // SY * SY
    for level, y in enumerate(range(bottom, top, SY)):
        exclusions = [
            (max(left, (x - HX) // SX * SX), min(right, ceildiv(xx + HX, SX) * SX))
            for _, x, b, xx, t, _ in poses.values()
            if b - HY < y + SY and t + HY > y
        ]
        x = left
        for low, high in merged(exclusions):
            if low > x:
                yield level, x, low, y
            x = max(x, high)
        if x < right:
            yield level, x, right, y


def routes(data: Inputs, poses: dict, rows: list) -> dict:
    side = data.side
    shelves = 1 + max(v[-1] for v in poses.values())
    rowrails = defaultdict(list)
    for level, left, right, y in rows:
        for j in (0, 1):
            rail = RAILS[(level + j) % 2][0]
            rowrails[rail, y + j * SY].append((left, right))
    paths = {}
    for index, (rail, _) in enumerate(RAILS):
        segments, vias = [], []

        def stripe(
            layer: int,
            width: int,
            x: int,
            y: int,
            xx: int,
            yy: int,
            *,
            output: list = segments,
        ) -> None:
            output.append((layer, width, x, y, xx, yy))

        def via(layer: int, x: int, y: int, *, output: list = vias) -> None:
            output.append((layer, x, y))

        trunks = (
            [DBU * (2 + 2 * index)]
            + [k * side // COLS + (-DBU if index == 0 else DBU) for k in range(1, COLS)]
            + [side - DBU * (4 - 2 * index)]
        )
        all_y = [y for name, y in rowrails if name == rail]
        for x in trunks:
            stripe(4, 960, x, min(all_y), x, max(all_y))
        for (net, y), intervals in rowrails.items():
            if net != rail:
                continue
            for left, right in merged(intervals):
                stripe(1, 340, left, y, right, y)
                available = [x for x in trunks if left + 140 <= x <= right - 140]
                assert available, (net, y, left, right)
                for x in available:
                    for k in (1, 2, 3):
                        via(k, x, y)
        pin_y = None
        for shelf in range(shelves):
            center = side * (2 * shelf + 1) // (2 * shelves)
            y = 140 + ((center - 140) // 560 + (8 if index else -8)) * 560
            # These fixed horizontal M5 wires span above all M4 SRAM finger terminals.
            stripe(5, 1860, trunks[0] - DBU // 2, y, trunks[-1] + DBU // 2, y)
            for x in trunks:
                via(4, x, y)
            for master, x, b, _, _, s in poses.values():
                if s != shelf:
                    continue
                for xl, yb, xr, yt in data.contacts[master, rail]:
                    cx = x + (xl + xr) // 2
                    assert b + yb + 140 <= y <= b + yt - 140 and xr - xl >= 280
                    via(4, cx, y)
            if shelf == 0:
                pin_y = y
                # Carry each supply to a single external M7 boundary terminal.
                for k in (5, 6):
                    via(k, trunks[0], y)
                stripe(7, 2800, 0, y, trunks[0] + DBU, y)
        paths[rail] = (segments, vias, pin_y)
    return paths


def build(root: Path, output: Path) -> None:
    data = parse(root)
    poses = centers(data)
    rows = list(legal_rows(data.side, poses))
    supply = routes(data, poses, rows)
    side = data.side
    lines = [
        "VERSION 5.8 ;",
        'DIVIDERCHAR "/" ;',
        'BUSBITCHARS "[]" ;',
        "DESIGN ChipTop ;",
        f"UNITS DISTANCE MICRONS {DBU} ;",
        f"DIEAREA ( 0 0 ) ( {side} {side} ) ;",
    ]
    for i, (level, x, xx, y) in enumerate(rows):
        orient = "N" if level % 2 == 0 else "FS"
        lines.append(
            f"ROW ROW_{level}_{i} {SITE} {x} {y} {orient} DO {(xx - x) // SX} BY 1 STEP {SX} 0 ;"
        )
    for axis, offset, pitch, layer in data.tracks:
        count = (side - offset) // pitch + 1
        lines.append(f"TRACKS {axis} {offset} DO {count} STEP {pitch} LAYER {layer} ;")
    lines.append(f"COMPONENTS {len(poses)} ;")
    for name, (master, x, y, _, _, _) in poses.items():
        lines.append(
            f"- {escaped(name)} {master} + FIXED ( {x} {y} ) N + HALO {HX} {HY} {HX} {HY} ;"
        )
    lines.extend(["END COMPONENTS", f"PINS {len(data.pins) + 2} ;"])
    for edge in range(4):
        pins = sorted(data.pins)[edge::4]
        for index, name in enumerate(pins):
            ideal = side * (index + 1) // (len(pins) + 1)
            offset = 140 if edge in (0, 2) else 190
            loc = offset + ((ideal - offset) // 560) * 560
            layer, x, y, box = [
                (5, 0, loc, "( 0 -140 ) ( 560 140 )"),
                (6, loc, 0, "( -140 0 ) ( 140 560 )"),
                (5, side, loc, "( -560 -140 ) ( 0 140 )"),
                (6, loc, side, "( -140 -560 ) ( 140 0 )"),
            ][edge]
            lines.append(
                f"- {name} + NET {name} + DIRECTION {data.pins[name]} + USE SIGNAL"
                f" + LAYER metal{layer} {box} + FIXED ( {x} {y} ) N ;"
            )
    for rail, use in RAILS:
        y = supply[rail][2]
        lines.append(
            f"- {rail} + NET {rail} + SPECIAL + DIRECTION INOUT + USE {use}"
            f" + LAYER metal7 ( 0 -1400 ) ( 2800 1400 ) + FIXED ( 0 {y} ) N ;"
        )
    lines.extend(["END PINS", "SPECIALNETS 2 ;"])
    for rail, use in RAILS:
        lines.append(f"- {rail} ( PIN {rail} ) ( * {rail} ) + USE {use}")
        parts = []
        segs, vias, _ = supply[rail]
        for layer, width, x, y, xx, yy in segs:
            shape = "FOLLOWPIN" if layer == 1 else "STRIPE"
            parts.append(
                f"metal{layer} {width} + SHAPE {shape} ( {x} {y} 0 ) ( {xx} {yy} 0 )"
            )
        for layer, x, y in vias:
            parts.append(f"metal{layer} 0 + SHAPE STRIPE ( {x} {y} ) via{layer}_0")
        lines.append("  + FIXED " + " \n    NEW ".join(parts) + " ;")
    lines.extend(["END SPECIALNETS", "END DESIGN"])
    output.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
