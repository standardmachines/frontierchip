"""Resolve issued ASAP7 physical inputs for both native participant tools."""

from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass
from pathlib import Path

from asap7_macros import MacroInputs, floorplan

# ORFS flow/platforms/asap7/config.mk, bc334a4aa4093a61080a56f4eb50087bd185dd23.
FILL_BASES = (
    "FILLERxp5",
    "FILLER",
    "DECAPx1",
    "DECAPx2",
    "DECAPx4",
    "DECAPx6",
    "DECAPx10",
)
LOGIC_GROUPS = {"AO", "INVBUF", "OA", "SEQ", "SIMPLE"}
CORNER = {"FF": "BC", "TT": "TC", "SS": "WC"}


def one(items: list[Path], description: str) -> Path:
    if len(items) != 1:
        raise ValueError(f"expected one issued {description}, found {len(items)}")
    return items[0]


@dataclass(frozen=True)
class Inputs:
    top: str
    seed: Path
    sdc: Path
    mapped: Path
    tech_lef: Path
    cell_lefs: tuple[Path, ...]
    macro_lefs: tuple[Path, ...]
    libs: tuple[Path, ...]
    vts: tuple[str, ...]
    corner: str
    fills: tuple[str, ...]
    setrc: Path
    rcx: Path
    macro: MacroInputs | None


def load(
    root: Path,
    seed: str | None,
    sdc: str | None,
    *,
    overlay: str | None = None,
    pdn: str | None = None,
) -> Inputs:
    root = root.resolve(strict=True)
    data = json.loads((root / "objective.json").read_bytes())
    if data["platform"] != "asap7" or not re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]*", data["top"]
    ):
        raise ValueError("expected an ASAP7 objective with a Verilog top identifier")
    roles = data["inputs"]
    moving = data.get("objective") == "floorplan"
    if moving != bool(roles.get("macro_policy")) or (not moving and (overlay or pdn)):
        raise ValueError(
            "the macro policy or floorplanning selection conflicts with the objective"
        )

    def paths(role: str) -> list[Path]:
        names = roles[role]
        if not isinstance(names, list) or not names or len(names) != len(set(names)):
            raise ValueError("missing or repeated objective input in " + role)
        result = []
        for name in names:
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[A-Za-z0-9_+./-]+", name)
                or any(part in (".", "..", "") for part in name.split("/"))
            ):
                raise ValueError("invalid issued path in " + role)
            path = root / name
            if (
                path.resolve(strict=True) != path
                or not path.is_file()
                or not path.stat().st_size
            ):
                raise ValueError("invalid issued file: " + name)
            result.append(path)
        return result

    def select(choices: list[Path], selection: str | None, role: str) -> Path:
        if not choices:
            raise ValueError("no issued " + role)
        if selection is None:
            return choices[0]
        selected = [p for p in choices if p.relative_to(root).as_posix() == selection]
        return one(selected, role + " matching the selection")

    layouts = paths("floorplan")
    geometry = select([p for p in layouts if p.suffix == ".odb"], seed, "floorplan ODB")
    constraints = paths("timing_constraints")
    route_constraints = (
        paths("route_constraints") if roles.get("route_constraints") else []
    )
    selected_sdc = (
        (route_constraints or constraints)[-1]
        if sdc is None
        else select(list(dict.fromkeys(route_constraints + constraints)), sdc, "SDC")
    )
    tech = paths("technology")
    libs = tuple(p for p in tech if p.name.endswith((".lib", ".lib.gz")))
    corners = set()
    groups: dict[str, set[str]] = {}
    library_names = set()
    for lib in libs:
        opener = gzip.open if lib.suffix == ".gz" else open
        with opener(lib, "rb") as source:
            header = source.read(128 << 10)
        match = re.search(
            rb'(?m)^\s*library\s*\(\s*"?([A-Za-z0-9_.+-]+)"?\s*\)', header
        )
        if not match or match[1] in library_names:
            raise ValueError("missing or duplicate issued Liberty library: " + str(lib))
        library_names.add(match[1])
        standard = re.match(
            rb"asap7sc7p5t_(AO|INVBUF|OA|SEQ|SIMPLE)_(R|L|SL)VT_(FF|TT|SS)_",
            match[1],
            re.I,
        )
        if standard:
            group, vt, corner = [s.decode().upper() for s in standard.groups()]
            if group in groups.setdefault(vt, set()):
                raise ValueError("duplicate issued standard-cell timing group")
            groups[vt].add(group)
            corners.add(corner)
    if (
        not groups
        or any(g != LOGIC_GROUPS for g in groups.values())
        or len(corners) != 1
    ):
        raise ValueError(
            "expected all five ASAP7 timing groups per VT at one issued corner"
        )
    tech_lefs, cell_lefs, macro_lefs = [], [], []
    fills: dict[str, set[str]] = {}
    for lef in [p for p in tech if p.name.endswith(".lef")]:
        content = lef.read_bytes()
        names = set(
            n.decode() for n in re.findall(rb"(?m)^\s*MACRO\s+(\S+)\s*$", content)
        )
        if not names:
            if not re.search(rb"(?m)^LAYER\s+M1\s*$", content):
                raise ValueError("unrecognized issued technology LEF: " + str(lef))
            tech_lefs.append(lef)
            continue
        present = {vt for vt in groups if "FILLER_ASAP7_75t_" + vt in names}
        if present:
            cell_lefs.append(lef)
            for vt in present:
                expected = {base + "_ASAP7_75t_" + vt for base in FILL_BASES}
                if vt in fills or not expected <= names:
                    raise ValueError(
                        "incomplete or duplicate issued filler masters for " + vt
                    )
                fills[vt] = expected
        else:
            macro_lefs.append(lef)
    if fills.keys() != groups.keys():
        raise ValueError("ASAP7 physical and timing VT families differ")
    return Inputs(
        data["top"],
        geometry,
        selected_sdc,
        one(paths("mapped_netlist"), "mapped Verilog netlist"),
        one(tech_lefs, "technology LEF"),
        tuple(cell_lefs),
        tuple(macro_lefs),
        libs,
        tuple(groups),
        CORNER[next(iter(corners))],
        tuple(base + "_ASAP7_75t_" + vt for vt in groups for base in FILL_BASES),
        one([p for p in tech if p.name == "setRC.tcl"], "wire RC model"),
        one([p for p in tech if p.suffix == ".rules"], "RCX rules file"),
        floorplan(
            root,
            geometry,
            paths("macro_policy"),
            layouts,
            tech,
            tuple(macro_lefs),
            overlay,
            pdn,
        )
        if moving
        else None,
    )
