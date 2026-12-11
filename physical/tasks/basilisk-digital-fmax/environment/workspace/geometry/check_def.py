"""Read back the DEF and check supply paths to each row rail and hard-macro LEF port."""

import argparse
import json
import re
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

from build import DEFAULT_PROJECTION, LAYERS, OUT, SX, SY, VIA, H, W, check, sha, source


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=DEFAULT_PROJECTION)
    parser.add_argument("def_path", type=Path, nargs="?", default=OUT / "fixed.def")
    args = parser.parse_args()
    _, boundary, macros, via_tech = source(args.projection)
    text = args.def_path.read_text()
    check(
        "DESIGN basilisk_digital_core ;" in text
        and f"DIEAREA ( 0 0 ) ( {W} {H} ) ;" in text,
        "wrong design/outline",
    )
    section = text.split("COMPONENTS 26 ;\n")[1].split("END COMPONENTS")[0]
    components = {}
    for name, master, x, y, orient in re.findall(
        r"(?m)^    - (\S+) (\S+) \+ FIXED \( (\d+) (\d+) \) ([NEWS]) ;$", section
    ):
        components[name] = master, int(x), int(y), orient
    expect = {m["name"]: (m["master"], *m["bbox"][:2], m["orient"]) for m in macros}
    check(
        components == expect and len(section.splitlines()) == 26,
        "macro hierarchy, geometry or status",
    )
    pins = {}
    for name, body in re.findall(
        r"(?ms)^    - (\S+)(.*?) ;",
        text.split("PINS 121 ;\n")[1].split("END PINS\n")[0],
    ):
        layer, a, b, c, d = re.search(
            r"\+ LAYER (\S+) \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)", body
        ).groups()
        x, y = map(int, re.search(r"\+ FIXED \( (\d+) (\d+) \) N", body).groups())
        pins[name] = layer, (x + int(a), y + int(b), x + int(c), y + int(d))
    check(set(pins) == set(boundary["pins"]) | {"VDD", "VSS"}, "pin membership")
    for p, v in boundary["pins"].items():
        check(pins[p] == (v["layer"], tuple(v["box_nm"])), "original pin extent " + p)
    rows = Counter()
    cells = 0
    rects = []
    for _row, x, y, o, k in re.findall(
        r"(?m)^ROW (\S+) CoreSite (\d+) (\d+) (N|FS) DO (\d+) BY 1 STEP 480 0 ;$", text
    ):
        x, y, k = map(int, (x, y, k))
        end = x + SX * k
        check(
            x % SX == y % SY == 0
            and k > 0
            and 0 <= x < end <= W
            and 0 <= y < y + SY <= H,
            "illegal row lattice",
        )
        check(o == ("N" if y // SY % 2 == 0 else "FS"), "incorrect rail polarity")
        for m in macros:
            a, b, c, d = m["bbox"]
            check(
                x >= c + 1000 or end <= a - 1000 or y >= d + 1000 or y + SY <= b - 1000,
                "site intersects SRAM or halo",
            )
        rows[y] += 1
        cells += k
        rects.append((x, y, end, y + SY))
    check(sum(rows.values()) == text.count("\nROW "), "unknown row record")
    special = text.split("SPECIALNETS 2 ;\n")[1].split("END SPECIALNETS")[0]
    reports = {}
    for name, body in re.findall(r"(?ms)^    - (VDD|VSS) (.*?)      ;", special):
        wires = defaultdict(list)
        cuts = [set() for _ in VIA]
        sockets = []
        for line in body.splitlines()[1:]:
            tokens = re.search(r"(?:\+ FIXED|NEW) (\w+) (\d+) (.*)", line)
            check(tokens, "unknown specialnet geometry")
            layer, width, rest = tokens.groups()
            width = int(width)
            if "+ SHAPE" in rest:
                x, y, u, v = map(
                    int,
                    re.search(
                        r"\( (\d+) (\d+) 0 \) \( (\d+) (\d+) 0 \)", rest
                    ).groups(),
                )
                wires[layer].append((x, y, u, v, width))
            else:
                x, y, via = re.fullmatch(r"\( (\d+) (\d+) \) (\w+)", rest).groups()
                i = VIA.index(via)
                check(layer == LAYERS[i] and width == 0, "wrong via layer")
                cuts[i].add((int(x), int(y)))
        vertical = {
            x
            for x, y, u, v, w in wires["TopMetal1"]
            if y == 0 and v == H and x == u and w == 8000
        }
        horizontal = {
            y
            for x, y, u, v, w in wires["TopMetal2"]
            if x == 0 and u == W and y == v and w == 8000
        }
        check(
            vertical
            and horizontal
            and cuts[5] == {(x, y) for x in vertical for y in horizontal},
            "split upper mesh",
        )
        player, pbox = pins[name]
        check(
            player == "TopMetal2" and any(pbox[1] < y < pbox[3] for y in horizontal),
            "disconnected supply terminal",
        )
        ys = defaultdict(list)
        for x, y in cuts[0]:
            check(
                all((x, y) in layer for layer in cuts[1:5]) and x in vertical,
                "floating row stack",
            )
            ys[y].append(x)
            for m in macros:
                a, b, c, d = m["bbox"]
                check(
                    not (a - 320 < x < c + 320 and b - 320 < y < d + 320),
                    "stack in a macro obstruction",
                )
        for y in ys:
            ys[y].sort()
        rails = defaultdict(list)
        for x, y, u, v, w in wires["Metal1"]:
            check(
                y == v
                and w == 440
                and name == ("VDD" if y // SY % 2 else "VSS")
                and y % SY == 0,
                "row rail phase/width",
            )
            off = bisect_left(ys[y], x)
            check(
                off < len(ys[y]) and ys[y][off] <= u, "row rail cannot reach upper grid"
            )
            rails[y].append((x, u))
        for x, y, u, v in rects:
            yy = y if ("VDD" if y // SY % 2 else "VSS") == name else v
            check(
                any(a <= x < u <= c for a, c in rails[yy]),
                "standard-cell sites lack followpin rail",
            )
        rows5 = defaultdict(list)
        for x, y, u, v, w in wires["Metal5"]:
            check(y == v and w == 640, "unknown M5 SRAM branch")
            check(
                any(x <= j <= u and (j, y) in cuts[4] for j in vertical),
                "floating SRAM M5 segment",
            )
            rows5[y].append((x, u))
        for x, y in cuts[3] - cuts[2]:
            check(any(a <= x <= b for a, b in rows5[y]), "detached M4 tap")
            sockets.append((x, y))
        count = 0
        pgterms = 0
        isolated = []
        for m in macros:
            layer_id, b, r, t = m["bbox"]
            nearby = [(x, y) for x, y in sockets if layer_id <= x <= r and b <= y <= t]
            for p, items in m["supply"].items():
                if ("VSS" if p.startswith("VSS") else "VDD") != name:
                    continue
                pgterms += 1
                check(
                    f"( * {p} )" in body or f"( {m['name']} {p} )" in body,
                    "missing macro terminal binding",
                )
                for layer, (a, c, d, e) in items:
                    if layer == "Metal4":
                        connected = any(
                            a + 145 <= x <= d - 145 and c + 145 <= y <= e - 145
                            for x, y in nearby
                        )
                    else:
                        yy = (c + e) // 2
                        connected = any(max(a, x) < min(d, u) for x, u in rails[yy])
                    if not connected:
                        isolated.append((m["name"], p, layer, (a, c, d, e)))
                    count += 1
        check(not isolated, "unconnected hard macro supply port " + str(isolated[:1]))
        reports[name] = {
            "checked_rows": len(rects),
            "checked_rails": sum(map(len, rails.values())),
            "hard_pins": pgterms,
            "hard_lef_ports_attached": count,
            "top_vertical_stripes": len(vertical),
            "top_horizontal_stripes": len(horizontal),
            "upper_mesh_intersections": len(cuts[5]),
        }
    check(set(reports) == {"VDD", "VSS"}, "wrong supply nets")
    result = {
        "sha256": sha(args.def_path),
        "design": "basilisk_digital_core",
        "macro_count": len(components),
        "rows": sum(rows.values()),
        "available_sites": cells,
        "matched_pins": len(pins),
        "pg_connectivity": reports,
        "type": "static DEF/LEF topology readback",
        "unmeasured": [
            "OpenDB import",
            "PSM",
            "foundry DRC",
            "detailed route",
            "timing",
            "EM/IR",
            "package/score",
        ],
    }
    (args.def_path.parent / "def-readback.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
