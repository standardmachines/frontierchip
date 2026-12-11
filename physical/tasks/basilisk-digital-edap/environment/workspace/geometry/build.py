"""Build the public Basilisk DEF with fixed SRAMs, delay macros and an unplaced digital core."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

OUT = Path(__file__).resolve().parent
DEFAULT_PROJECTION = Path.cwd()
PINS = "57a8656c5db680d347b5fb65a8fd73ce0e4151912d271422565eba3f125fd972"
RING = "9b3349fd412ec3ba64ec77290b8f780d77be3cb06987c480d316c3c073d59101"
MAP = "d01faba8d98dcb46c02e02056c65fa289be1f8127b29dcc5a7d6e5b9a775b671"
W, H = 5429280, 4675860
SX, SY, HALO = 480, 3780, 1000
SUPPLIES = {"VDD": "POWER", "VSS": "GROUND"}
LAYERS = ["Metal1", "Metal2", "Metal3", "Metal4", "Metal5", "TopMetal1", "TopMetal2"]
VIA = ["Via1_XX", "Via2_XX", "Via3_XX", "Via4_XX", "TopVia1EWNS", "TopVia2EWNS"]
PG_WIDTH, PG_PITCH, PG_GAP = 8000, 120000, 16000
XS = {
    n: list(range(30000 + i * (PG_WIDTH + PG_GAP), W - 4000, PG_PITCH))
    for i, n in enumerate(SUPPLIES)
}
YS = {
    n: list(range(35000 + i * (PG_WIDTH + PG_GAP), H - 4000, PG_PITCH))
    for i, n in enumerate(SUPPLIES)
}
LEF_SHA = {
    "RM_IHPSG13_1P_2048x64_c2_bm_bist": (
        "630e1f2efcf0c4c512fa53760bb7451f4fcf7155e6265d887c936dcf65be4bea"
    ),
    "RM_IHPSG13_1P_256x48_c2_bm_bist": (
        "5d6da80c6cb9266cdc2810695899a068f93bdfcd819f7cb4bef5320ed0eb2598"
    ),
    "RM_IHPSG13_1P_512x64_c2_bm_bist": (
        "93aced65c204c35cc3a9e0315048346df149b6957fd95787df1a2ee0b1bb274b"
    ),
    "delay": "29cea6151c6d2b107fa3c58030de52e6497d6681c5577c3148442699edcb222c",
    "cells": "c7575039af0b124e1834c407bfb9ac7a2db576d1e3533d98474dad3fbc2af589",
    "tech": "054f5b7b24d72365b4b1088be1331e04c1c2e3805de9f99c37e71938ed231efc",
}
DEF_MAC = re.compile(r"(?m)^    - (\S+) (\S+) \+ FIXED \( (\d+) (\d+) \) ([NWES]) ;$")


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def gitsha(p: Path) -> str:
    data = p.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def nm(s: str) -> int:
    integer = Decimal(s) * 1000
    check(integer == int(integer), "non-integral LEF geometry")
    return int(integer)


def merge(spans: list) -> list:
    acc = []
    for x, y in sorted(spans):
        if acc and x <= acc[-1][1]:
            acc[-1] = (acc[-1][0], max(acc[-1][1], y))
        else:
            acc.append((x, y))
    return acc


def orient_box(box: tuple, x: int, y: int, w: int, h: int, orient: str) -> tuple:
    def pos(a: int, b: int) -> tuple[int, int]:
        return {"N": (a, b), "S": (w - a, h - b), "W": (h - b, a), "E": (b, w - a)}[
            orient
        ]

    a, b = pos(*box[:2])
    c, d = pos(*box[2:])
    return x + min(a, c), y + min(b, d), x + max(a, c), y + max(b, d)


def source(proj: Path) -> tuple:
    boundary = proj / "geometry/digital-boundary.json"
    ring = proj / "geometry/released-ring.def"
    check(
        sha(boundary) == PINS and sha(ring) == RING and sha(proj / "mapped.v") == MAP,
        "unrecognized digital parent projection",
    )
    docs = json.loads(boundary.read_bytes())
    orig = ring.read_text()
    check(
        docs["top"] == "basilisk_digital_core" and docs["corners_nm"] == [0, 0, W, H],
        "wrong public boundary",
    )
    for name, digest in LEF_SHA.items():
        check(
            sha(proj / "technology" / (name + ".lef")) == digest, "pinned LEF " + name
        )
    check(
        gitsha(OUT / "power_grid.tcl") == "32bef04b26220871bafaabab756790801836c47d"
        and gitsha(OUT / "power_grid_stripes.tcl")
        == "86e82c3a2460835cba221b89d6a589de9937fa3c",
        "Basilisk power recipe Git blobs",
    )
    cell = (proj / "technology/cells.lef").read_text()
    check(
        re.search(r"(?s)SITE\s+CoreSite\s+.*?SIZE\s+0\.48 BY 3\.78 ;", cell)
        and "RECT 0 -0.22 3.36 0.22" in cell
        and "RECT 0 3.56 3.36 4" in cell,
        "CoreSite/rail source",
    )
    text = (proj / "mapped.v").read_text()
    mapped = dict(
        (n.lstrip("\\"), m)
        for m, n in re.findall(
            r"(?m)^  (RM_IHP\S+|delay_line_D4_O1_6P000) (\S+) +\($", text
        )
    )
    ports = {}
    for direction, high, low, n in re.findall(
        r"(?m)^  (input|output) (?:\[(\d+):(\d+)\] )?(\w+);$", text
    ):
        ports.update(
            {
                p: direction
                for p in (
                    [n]
                    if not high
                    else [f"{n}[{i}]" for i in range(int(low), int(high) + 1)]
                )
            }
        )
    check(
        ports == {n: v["direction"] for n, v in docs["pins"].items()}
        and len(ports) == 119,
        "mapped signal terminals",
    )
    shapes = {}
    for master in sorted(set(mapped.values())):
        path = (
            proj
            / "technology"
            / ("delay.lef" if master.startswith("delay") else master + ".lef")
        )
        lef = path.read_text()
        sz = tuple(nm(i) for i in re.search(r"SIZE (\S+) BY (\S+) ;", lef).groups())
        ps = {}
        for n, b in re.findall(r"(?ms)^  PIN (\S+)\s*\n(.*?)^  END \1\s*$", lef):
            m = re.search(r"USE (POWER|GROUND) ;", b)
            if not m:
                continue
            records = re.findall(
                r"(?ms)\bPORT\s+LAYER (\w+) ;\s+RECT\s+([^;]+) ;\s+END", b
            )
            check(
                len(records) == len(re.findall(r"(?m)^\s*PORT\s*$", b)),
                "unread LEF supply port: " + n,
            )
            ps[n] = [(layer_id, tuple(map(nm, r.split()))) for layer_id, r in records]
        shapes[master] = sz, ps
    macros = []
    for old, master, x, y, o in DEF_MAC.findall(orig):
        check(old.startswith("i_iguana_soc."), "unexpected source hierarchy")
        n = "core." + old.split(".", 1)[1]
        check(
            mapped.get(n.replace("\\", "")) == master, "hard instance missing from map"
        )
        (w, h), ps = shapes[master]
        x, y = int(x), int(y)
        box = orient_box((0, 0, w, h), x, y, w, h, o)
        mac = {
            "original": old,
            "name": n,
            "master": master,
            "orient": o,
            "bbox": box,
            "supply": {},
        }
        for p, rects in ps.items():
            mac["supply"][p] = [
                (layer_id, orient_box(r, x, y, w, h, o)) for layer_id, r in rects
            ]
        macros.append(mac)
    check(len(set(m["name"] for m in macros)) == len(mapped) == 26, "hard macro census")
    for i, a in enumerate(macros):
        x, y, r, t = a["bbox"]
        check(0 <= x < r <= W and 0 <= y < t <= H, "macro outside")
        for b in macros[:i]:
            layer_id, d, k, u = b["bbox"]
            check(r <= layer_id or k <= x or t <= d or u <= y, "overlapping macros")
    tech = (proj / "technology/tech.lef").read_text()
    vias = {}
    for i, name in enumerate(VIA):
        block = re.search(
            r"(?ms)^Via +" + name + r" DEFAULT\s*\n(.*?)^\s*END " + name + r"\s*$", tech
        )[1]
        rect = {
            layer_id: tuple(map(nm, v.split()))
            for layer_id, v in re.findall(r"LAYER (\S+) ;\s+RECT (.*?) ;", block)
        }
        check(
            LAYERS[i] in rect and LAYERS[i + 1] in rect,
            "incomplete default via: " + name,
        )
        vias[name] = rect
    return orig, docs, macros, vias


class Grid:
    def __init__(self) -> None:
        self.segments = {n: set() for n in SUPPLIES}
        self.cut = {n: set() for n in SUPPLIES}
        self.contacts = Counter()
        self.macro_contacts = []

    def wire(
        self,
        n: str,
        layer_id: int,
        width: int,
        x: int,
        y: int,
        r: int,
        t: int,
        shape: str = "STRIPE",
    ) -> None:
        check(x == r or y == t, "diagonal supply wire")
        self.segments[n].add(
            (layer_id, width, min(x, r), min(y, t), max(x, r), max(y, t), shape)
        )

    def via(self, n: str, layer: int, x: int, y: int) -> None:
        self.cut[n].add((layer, x, y))

    def stack(self, n: str, x: int, y: int) -> None:
        for layer_id in range(5):
            self.via(n, layer_id, x, y)


def author(proj: Path) -> tuple:
    orig, bound, macros, via_defs = source(proj)
    grid = Grid()
    rows = []
    rails = defaultdict(list)
    row_sites = 0
    dropped = 0
    for n in SUPPLIES:
        for x in XS[n]:
            grid.wire(n, 5, PG_WIDTH, x, 0, x, H)
            for y in YS[n]:
                grid.via(n, 5, x, y)
        for y in YS[n]:
            grid.wire(n, 6, PG_WIDTH, 0, y, W, y)
    # Keep the lowest and highest standard-cell rail widths inside the padless boundary.
    for i in range(1, H // SY - 1):
        y = i * SY
        cuts = [(0, SX), (W - SX, W)]
        for m in macros:
            layer_id, b, r, t = m["bbox"]
            if b - HALO < y + SY and y < t + HALO:
                cuts.append(
                    (
                        max(0, (layer_id - HALO) // SX * SX),
                        min(W, -(-(r + HALO) // SX) * SX),
                    )
                )
        blocks = merge(cuts)
        for part, ((_, start), (end, _)) in enumerate(
            zip(blocks, blocks[1:], strict=False)
        ):
            if start >= end:
                continue
            ok = all(
                any(start + 1000 <= x <= end - 1000 for x in XS[n]) for n in SUPPLIES
            )
            if not ok:
                dropped += (end - start) // SX
                continue
            sites = (end - start) // SX
            row_sites += sites
            rows.append(
                f"ROW ROW_{i}_{part} CoreSite {start} {y} {'N' if i % 2 == 0 else 'FS'} "
                f"DO {sites} BY 1 STEP {SX} 0 ;"
            )
            for yy in (y, y + SY):
                rails[yy].append((start, end))
    for y, spans in rails.items():
        n = "VDD" if (y // SY) % 2 else "VSS"
        for start, end in merge(spans):
            grid.wire(n, 0, 440, start, y, end, y, "FOLLOWPIN")
            # Every disconnected row fragment gets its own path to a vertical supply stripe.
            choices = [x for x in XS[n] if start + 1000 <= x <= end - 1000]
            check(choices, "unpowered row segment")
            for x in choices:
                grid.stack(n, x, y)
    for m in macros:
        layer_id, b, r, t = m["bbox"]
        for p, ports in m["supply"].items():
            n = "VSS" if p.startswith("VSS") else "VDD"
            for layer, (a, c, d, e) in ports:
                if layer == "Metal1":
                    # Delay-line rails match the alternating row polarity; extend
                    # laterally before stacking outside OBS.
                    y = (c + e) // 2
                    x = d - 1000
                    check(
                        layer_id == 0
                        and m["orient"] == "N"
                        and y % SY == 0
                        and (y // SY % 2) == (n == "VDD"),
                        "delay supply phase",
                    )
                    target = next(v for v in XS[n] if v > r + HALO + 1000)
                    check(
                        all(
                            other is m
                            or not (
                                other["bbox"][0] < target
                                and other["bbox"][2] > r
                                and other["bbox"][1] - HALO
                                < y
                                < other["bbox"][3] + HALO
                            )
                            for other in macros
                        ),
                        "delay connection blocked",
                    )
                    grid.wire(n, 0, 440, x, y, target, y, "FOLLOWPIN")
                    grid.stack(n, target, y)
                else:
                    check(layer == "Metal4", "unexpected SRAM supply layer")
                    # Separate the two M5 branch networks onto disjoint 2-um phases
                    # with 1-um centre separation.
                    phase = 0 if n == "VDD" else 1000
                    ys = range(c + 400 + (-(c + 400 - phase)) % 2000, e - 399, 2000)
                    check(len(ys) > 0, "SRAM port too narrow for its via/track")
                    y = ys[len(ys) // 2]
                    x = ((a + d) // 10) * 5
                    check(
                        a + 300 <= x <= d - 300 and c + 300 <= y <= e - 300,
                        "SRAM via landing",
                    )
                    possible = [v for v in XS[n] if layer_id + 1000 <= v <= r - 1000]
                    target = min(possible, key=lambda v: abs(v - x))
                    grid.via(n, 3, x, y)
                    grid.wire(
                        n, 4, 640, min(x, target) - 325, y, max(x, target) + 325, y
                    )
                    grid.via(n, 4, target, y)
                grid.contacts[(m["name"], p)] += 1
                grid.macro_contacts.append((n, layer, a, c, d, e, x, y))
    return orig, bound, macros, via_defs, grid, rows, row_sites, dropped


def rect_for(wire: tuple) -> tuple:
    layer_id, w, x, y, r, t, _ = wire
    return (x - w // 2, y, x + w // 2, t) if x == r else (x, y - w // 2, r, y + w // 2)


def verify(grid: Grid, via_defs: dict, bound: dict) -> dict:
    # Exact cross-net touching/intersection and conservative minimum separation on
    # every occupied cut/metal layer.
    buckets = defaultdict(list)
    shape_count = Counter()
    clearances = {
        "Metal1": 180,
        "Metal2": 240,
        "Metal3": 240,
        "Metal4": 240,
        "Metal5": 240,
        "TopMetal1": 1640,
        "TopMetal2": 5000,
    }

    def tiles(a: int, c: int, d: int, e: int) -> Iterator[tuple[int, int]]:
        for i in range(a // 48000, d // 48000 + 1):
            for j in range(c // 16000, e // 16000 + 1):
                yield i, j

    def conductors(n: str) -> Iterator[tuple]:
        for wire in grid.segments[n]:
            yield LAYERS[wire[0]], rect_for(wire)
        for i, x, y in grid.cut[n]:
            for layer, (a, c, d, e) in via_defs[VIA[i]].items():
                yield layer, (x + a, y + c, x + d, y + e)

    def add(layer: str, rect: tuple) -> None:
        for i, j in tiles(*rect):
            buckets[layer, i, j].append(rect)

    def require_clear(layer: str, rect: tuple, gap: int) -> None:
        a, c, d, e = rect
        for i, j in tiles(a - gap, c - gap, d + gap, e + gap):
            for v in buckets.get((layer, i, j), ()):
                r, t, z, u = v
                if a - gap < z and d + gap > r and c - gap < u and e + gap > t:
                    raise ValueError(
                        f"opposed supply/pin spacing on {layer}: {rect} vs {v}"
                    )

    for item in bound["pins"].values():
        add(item["layer"], tuple(item["box_nm"]))
    for n in ("VSS", "VDD"):
        for layer_id, rect in conductors(n):
            a, c, d, e = rect
            check(
                0 <= a < d <= W and 0 <= c < e <= H and not any(z % 5 for z in rect),
                f"off-grid/out-of-bounds {layer_id} {rect}",
            )
            # The first pass tests signal pins. The second tests both signals and the
            # full opposing rail.
            require_clear(layer_id, rect, clearances.get(layer_id, 220))
            shape_count[layer_id] += 1
        if n == "VSS":
            for layer_id, rect in conductors(n):
                add(layer_id, rect)
    for _rail, _layer, a, c, d, e, x, y in grid.macro_contacts:
        check(a <= x <= d and c <= y <= e, "uncontacted hard macro physical PG port")
    return dict(shape_count)


def emit(constructed: tuple, output: Path) -> None:
    orig, bound, macros, via_defs, grid, rows, sites, dropped = constructed
    # The companion mapped Verilog owns all logical connections and unplaced standard cells.
    pre = orig[: orig.index("TRACKS")].replace(
        "basilisk_inner_geometry_only", "basilisk_digital_core"
    )
    tracks = orig[orig.index("TRACKS") : orig.index("COMPONENTS")]
    pins = orig[orig.index("PINS 119") : orig.index("END PINS")].replace(
        "PINS 119", "PINS 121"
    )
    with output.open("w") as f:
        f.write(pre + "\n".join(rows) + "\n" + tracks + f"COMPONENTS {len(macros)} ;\n")
        for m in macros:
            x, y, *_ = m["bbox"]
            f.write(
                f"    - {m['name']} {m['master']} + FIXED ( {x} {y} ) {m['orient']} ;\n"
            )
        f.write("END COMPONENTS\n" + pins)
        for n, use in SUPPLIES.items():
            f.write(
                f"    - {n} + NET {n} + SPECIAL + DIRECTION INOUT + USE {use}\n"
                "      + PORT + LAYER TopMetal2 ( -4000 -4000 ) ( 4000 4000 )"
                f" + FIXED ( 4000 {YS[n][0]} ) N ;\n"
            )
        f.write("END PINS\nSPECIALNETS 2 ;\n")
        for n, use in SUPPLIES.items():
            f.write(f"    - {n} ( PIN {n} ) ( * {n} )")
            for m in macros:
                for pin in m["supply"]:
                    if pin != n and pin.startswith(n):
                        f.write(f" ( {m['name']} {pin} )")
            f.write(f" + USE {use}\n")
            lead = "      + FIXED"
            for layer_id, w, x, y, r, t, shape in sorted(grid.segments[n]):
                f.write(
                    f"{lead} {LAYERS[layer_id]} {w} + SHAPE {shape} ( {x} {y} 0 ) ( {r} {t} 0 )\n"
                )
                lead = "        NEW"
            for i, x, y in sorted(grid.cut[n]):
                f.write(f"{lead} {LAYERS[i]} 0 ( {x} {y} ) {VIA[i]}\n")
            f.write("      ;\n")
        f.write("END SPECIALNETS\nEND DESIGN\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=DEFAULT_PROJECTION)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    building = author(args.projection)
    orig, bound, macros, via_defs, grid, rows, sites, dropped = building
    stats = verify(grid, via_defs, bound)
    final = args.output / "fixed.def"
    emit(building, final)
    geom = {
        "schema": 1,
        "design": "basilisk_digital_core",
        "status": "static_floorplan_overlay",
        "mapped_sha256": MAP,
        "original_commit": "560f00f1c14a7f2f22861df6bb4816eacf7f2e7e",
        "technology_commit": "bc334a4aa4093a61080a56f4eb50087bd185dd23",
        "boundary_sha256": PINS,
        "source_ring_sha256": RING,
        "def_sha256": sha(final),
        "build_sha256": sha(Path(__file__)),
        "sources": LEF_SHA,
        "power_grid": {
            "power_grid.tcl_git_blob": gitsha(OUT / "power_grid.tcl"),
            "power_grid_stripes.tcl_git_blob": gitsha(OUT / "power_grid_stripes.tcl"),
        },
        "outline_nm": [W, H],
        "site_nm": [SX, SY],
        "rows_and_pieces": len(rows),
        "sites": sites,
        "sites_removed_for_disconnected_slivers": dropped,
        "fixed_macros": [
            {k: m[k] for k in ("name", "master", "bbox", "orient")} for m in macros
        ],
        "signal_pins": 119,
        "supply_pins": 2,
        "hard_macro_supply_terms": len(grid.contacts),
        "hard_macro_supply_ports": sum(grid.contacts.values()),
        "source_rotations": dict(Counter(m["orient"] for m in macros)),
        "placed_standard_cells": 0,
        "mapped_standard_cells": 674215,
        "pdn": {
            "core_grid_width_pitch_spacing_nm": [PG_WIDTH, PG_PITCH, PG_GAP],
            "core_grid_offsets_nm": [30000, 35000],
            "followpin_width_nm": 440,
            "macro_halo_nm": HALO,
            "all_emitted_geometry_checks": stats,
            "wire_segments": {n: len(s) for n, s in grid.segments.items()},
            "named_via_instances": {n: len(s) for n, s in grid.cut.items()},
        },
        "scope": (
            "Physical floorplan overlay for the separately linked public mapped.v. "
            "Keeps the source two-way ring macro geometry and pin rectangles. Authors "
            "site-cut rows, Metal1 rails and a padless two-rail grid. Native import, "
            "PSM, detailed DRC, timing, routing, EM and IR remain unmeasured."
        ),
    }
    (args.output / "source-check.json").write_text(
        json.dumps(geom, sort_keys=True, indent=2) + "\n"
    )
    print(
        geom["def_sha256"],
        len(rows),
        sites,
        len(grid.contacts),
        sum(grid.contacts.values()),
    )


if __name__ == "__main__":
    main()
