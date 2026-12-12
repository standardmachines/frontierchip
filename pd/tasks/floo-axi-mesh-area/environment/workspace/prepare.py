"""Assemble the mapped FlooNoC hierarchy and construct its unrouted Nangate45 boundary."""

import argparse
import hashlib
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

TOP = "floo_axi_mesh_noc"
ROUTER = "floo_mesh_router"
SITE = "FreePDK45_38x28_10R_NP_162NW_34O"
DIE = 3_800_000
DBU = 2000
MARGIN = 5 * DBU
BUSES = {
    "cluster_axi_in_req_i": (249, 16),
    "cluster_axi_in_rsp_o": (84, 16),
    "cluster_axi_out_req_o": (245, 16),
    "cluster_axi_out_rsp_i": (80, 16),
    "hbm_axi_out_req_o": (245, 4),
    "hbm_axi_out_rsp_i": (80, 4),
}
CONTROL = ("clk_i", "rst_ni", "test_enable_i")


def banks() -> dict[str, list[str]]:
    """Keep each cluster lane together and order the HBM interfaces by mesh row."""
    faces = {face: [] for face in ("left", "right", "bottom", "top")}
    for order, (bus, (width, count)) in enumerate(BUSES.items()):
        for bank in range(count):
            x, y = divmod(bank, 4)
            if count == 4:
                face, position = "left", (bank, 0)
            elif x == 3:
                face, position = "right", (y, 0)
            elif x == 0 and y in (1, 2):
                face, position = "left", (y, 1)
            else:
                face, position = ("top" if y >= 2 else "bottom"), (x, y)
            for bit in range(width):
                faces[face].append(
                    (position, order, bit, f"{bus}[{bank * width + bit}]")
                )
    for i, name in enumerate(CONTROL):
        faces["right"].append(((4, 0), 0, i, name))
    return {face: [v[3] for v in sorted(items)] for face, items in faces.items()}


def technology_grid(root: Path) -> dict:
    tech = (root / "technology/tech.lef").read_text()
    track_file = (root / "technology/make_tracks.tcl").read_text()
    if f"DATABASE MICRONS {DBU} ;" not in tech:
        raise ValueError("wrong Nangate database units")
    tracks = {}
    for layer, x0, xp, y0, yp in re.findall(
        r"^make_tracks (\w+) -x_offset ([\d.]+) -x_pitch ([\d.]+) "
        r"-y_offset ([\d.]+) -y_pitch ([\d.]+)$",
        track_file,
        re.M,
    ):
        block = re.search(rf"^LAYER {layer}$.*?^END {layer}$", tech, re.M | re.S)[0]
        width = re.search(r"^\s*WIDTH ([\d.]+) ;$", block, re.M)[1]
        tracks[layer] = tuple(int(Decimal(n) * DBU) for n in (x0, xp, y0, yp, width))
    if len(tracks) != 10:
        raise ValueError("the complete Nangate routing stack is required")
    return tracks


def geometry(root: Path, ports: dict) -> str:
    grid = technology_grid(root)
    header = [
        "VERSION 5.8 ;",
        'DIVIDERCHAR "/" ;',
        'BUSBITCHARS "[]" ;',
        f"DESIGN {TOP} ;",
        f"UNITS DISTANCE MICRONS {DBU} ;",
        f"DIEAREA ( 0 0 ) ( {DIE} {DIE} ) ;",
    ]
    site_x, site_y = 380, 2800
    left = (MARGIN + site_x - 1) // site_x * site_x
    bottom = (MARGIN + site_y - 1) // site_y * site_y
    sites = (DIE - MARGIN - left) // site_x
    for i, y in enumerate(range(bottom, DIE - MARGIN - site_y + 1, site_y)):
        header.append(
            f"ROW ROW_{i} {SITE} {left} {y} {('N', 'FS')[i % 2]} DO {sites} BY 1 STEP {site_x} 0 ;"
        )
    for layer, (x0, xp, y0, yp, width) in grid.items():
        for axis, start, pitch in (("X", x0, xp), ("Y", y0, yp)):
            if 2 * start < width:
                start += pitch
            count = (DIE - width // 2 - start) // pitch + 1
            header.append(
                f"TRACKS {axis} {start} DO {count} STEP {pitch} LAYER {layer} ;"
            )
    pins = {}
    for face, names in banks().items():
        side = face in ("left", "right")
        layer = "metal5" if side else "metal6"
        x0, xp, y0, yp, width = grid[layer]
        start, pitch = (y0, yp) if side else (x0, xp)
        first = (MARGIN - start + pitch - 1) // pitch
        last = (DIE - MARGIN - start) // pitch
        if last - first < 2 * (len(names) - 1):
            raise ValueError(f"insufficient two-track spacing on {face}")
        half = width // 2
        for i, name in enumerate(names):
            coordinate = start + pitch * (
                first + i * (last - first) // (len(names) - 1)
            )
            edge = half if face in ("left", "bottom") else DIE - half
            x, y = (edge, coordinate) if side else (coordinate, edge)
            direction = ports[name.partition("[")[0]][0].upper()
            pins[name] = (
                f"    - {name} + NET {name} + DIRECTION {direction} + USE SIGNAL\n"
                f"      + PORT\n        + LAYER {layer} ( {-half} {-half} ) ( {half} {half} )\n"
                f"        + FIXED ( {x} {y} ) N ;"
            )
    if len(pins) != 11831:
        raise ValueError("mesh boundary must contain 11,831 signal pins")
    header.extend(("COMPONENTS 0 ;", "END COMPONENTS", f"PINS {len(pins)} ;"))
    header.extend(pins[name] for name in sorted(pins))
    header.extend(("END PINS", f"NETS {len(pins)} ;"))
    header.extend(
        f"    - {name} ( PIN {name} ) + USE SIGNAL ;" for name in sorted(pins)
    )
    return "\n".join([*header, "END NETS", "END DESIGN", ""])


def prepare(root: Path) -> None:
    parent = (root / "mapping/parent.v").read_bytes()
    router = (root / "mapping/router.v").read_bytes()
    masters = set(
        re.findall(rb"^MACRO (\S+)", (root / "technology/cells.lef").read_bytes(), re.M)
    )
    for data, module, stdcells, routers in (
        (parent, TOP, 109716, 16),
        (router, ROUTER, 15454, 0),
    ):
        if re.findall(rb"^module (\w+)", data, re.M) != [module.encode()]:
            raise ValueError(f"incorrect module boundary for {module}")
        cells = Counter(re.findall(rb"^  (\w+) \S+ +\(", data, re.M))
        if (
            cells.pop(ROUTER.encode(), 0) != routers
            or sum(cells.values()) != stdcells
            or not cells.keys() <= masters
        ):
            raise ValueError(f"unexpected cells in {module}")
    ports = {
        name: (direction, int(msb) + 1 if msb else 1)
        for direction, msb, name in re.findall(
            r"^  (input|output) (?:\[(\d+):0\] )?(\w+);", parent.decode(), re.M
        )
    }
    expected = {
        name: ("input" if name.endswith("_i") else "output", w * n)
        for name, (w, n) in BUSES.items()
    }
    if ports != expected | {name: ("input", 1) for name in CONTROL}:
        raise ValueError("unexpected AXI port widths or directions")
    for name, content in (
        ("mapped/mesh.v", router + parent),
        ("geometry/fixed.def", geometry(root, ports).encode()),
    ):
        output = root / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)
        print(f"{hashlib.sha256(content).hexdigest()}  {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projection", type=Path)
    prepare(parser.parse_args().projection)
