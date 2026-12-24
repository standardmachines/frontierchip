#!/usr/bin/env python3
"""Generate signoff-rules.md, the per-task list of signoff conditions with that design's limits.

The numbers in signoff_facts.json were measured on each starting layout with the
grader's own functions. This script joins them with the task's closure-geometry.json
and writes environment/workspace/signoff-rules.md. All other text is fixed.

  signoff_rules.py            write the file and the prompt's tap sentence for every task
  signoff_rules.py --check    fail if either is missing or stale, or a starting layout
                              no longer matches the one that was measured
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

WORKSPACE = "environment/workspace"
RULES_FILE = "signoff-rules.md"
FACTS_PATH = Path(__file__).resolve().with_name("signoff_facts.json")
# The grader refuses signal wire wider than this multiple of the layer default,
# whatever the nondefault rule itself allows.
SIGNAL_WIDTH_FACTOR = 2
# Rules that follow from one design's netlist or SDC, not from its starting layout.
TIMING_RULES = {
    "mempool-tile": (
        "Every pin on the `clk_i` network must have a rise and fall slew of at most 30 ps, at every "
        "clock period. `report_check_types -max_slew` does not check this once clocks are "
        "propagated, so read the clock pin slews directly."
    ),
}
SUPPLY_RULES = {
    "riscboy-180": (
        "Build the power grid from the supplied `routes/pdn.tcl`, which you may edit. Do not use "
        "the stock ORFS file `pdn_grid_strategy_9t_6M.cfg`: its via cuts overlap, so signoff "
        "rejects them."
    ),
}
# Resistances that an agent needs to repeat signoff's extraction or IR-drop check.
IR_DROP_RULES = {
    "spectravel-spectrometer": (
        "Before `analyze_power_grid`, set the via resistances the grader uses; without them "
        "OpenROAD stops with `PSM-0021`: `foreach {v r} {mcon 9.249146E-3 via 4.5E-3 via2 "
        "3.368786E-3 via3 0.376635E-3 via4 0.00580E-3} {set_layer_rc -via $v -resistance $r}`."
    ),
}
# The only special wires on a signal net that the grader accepts. They need a pad.
COVERED_PAD_WIRES = (
    ", unless each lies inside one box of the net's own port pin on the same layer and the net's "
    "touching pins connect it without them"
)
LOGIC_RULES = {
    "quadrocket-cluster": "Do not put buffers or inverters on nets driven by `TBUF_X1` cells.",
    "spectravel-spectrometer": "Do not put buffers or inverters on the `analog_io[30:0]` nets.",
}


POINTER = (
    f"`{RULES_FILE}` lists the remaining signoff conditions on pins, macros, routing, supplies, "
    "logic and timing, with this design's numeric limits."
)
TAP_LINE = re.compile(r"^(?:Keep well-tap coverage\.|The starting layout has no `CORE_WELLTAP`).*$", re.M)


def load_facts(path: Path = FACTS_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _microns(dbu: int, units: int) -> str:
    """Exact decimal microns: every supported database unit divides 10,000."""
    whole, rest = divmod(dbu * 10_000 // units, 10_000)
    return f"{whole}.{rest:04d}".rstrip("0").rstrip(".")


def _table(header: tuple[str, ...], rows: list[tuple]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|---|" + "---:|" * (len(header) - 1),
        *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows),
        "",
    ]


def _bullets(*items: str) -> list[str]:
    return [*(f"- {item}" for item in items), ""]


def tap_sentence(facts: dict) -> str:
    """The well-tap line of instruction.md."""
    if not facts.get("taps"):
        return (
            "The starting layout has no `CORE_WELLTAP` cells, so signoff does not check tap distance."
        )
    units = facts["units_per_um"]
    return (
        "Keep well-tap coverage. Every placed logic cell needs one `CORE_WELLTAP` cell within "
        f"{_microns(facts['tap_max_x'], units)} µm horizontally and "
        f"{_microns(facts['tap_max_y'], units)} µm vertically, measured as the gaps between their "
        "boxes. The same tap must meet both limits."
    )


def _names(names) -> str:
    return ", ".join(f"`{name}`" for name in names)


def _signal_pins(facts: dict, exact: bool) -> list[str]:
    units = facts["units_per_um"]
    if exact:
        return [
            "## Signal pins",
            "",
            *_bullets(
                "Keep every signal pin as it is in the starting layout: name, net, direction, use, "
                "layer, box, location and orientation.",
                "A SIGNAL output may move to another net, for example behind a new buffer.",
                "A `PLACED` pin may become `FIXED`.",
            ),
        ]
    rows = [
        (
            edge["edge"].capitalize(),
            edge["layer"],
            edge["pins"],
            _microns(edge["span"], units),
            _microns(edge["reach"], units),
            _microns(edge["overhang"], units),
        )
        for edge in facts["pin_classes"]
    ]
    return [
        "## Signal pins",
        "",
        *_bullets(
            "Keep every pin's name, direction, use and net. A SIGNAL output may move to another "
            "net, for example behind a new buffer.",
            "Keep every pin on its original edge as one box. Do not add boxes.",
            "Keep the order of pin centers along each edge. A pin may not extend past the center "
            "of the next pin.",
            "Stay within the limits below. A pin left unchanged on an unchanged die is exempt.",
        ),
        *_table(
            (
                "Edge",
                "Starting layer",
                "Pins",
                "Max length along edge (µm)",
                "Max reach into die (µm)",
                "Max overhang past edge (µm)",
            ),
            rows,
        ),
        "Reach is measured from the die edge to the pin's innermost side.",
        *(
            [
                "On an unchanged die, a pin that extends past the edge must keep its exact original "
                "box."
            ]
            if any(edge["overhang"] for edge in facts["pin_classes"])
            else []
        ),
        "",
    ]


def _well_taps(facts: dict) -> list[str]:
    if not facts.get("taps"):
        return []
    units = facts["units_per_um"]
    x, y = facts["tap_max_x"], facts["tap_max_y"]
    return [
        "## Well taps",
        "",
        f"Every placed logic cell needs one `CORE_WELLTAP` cell within {_microns(x, units)} µm "
        f"horizontally ({x} DBU) and {_microns(y, units)} µm vertically ({y} DBU). The same tap "
        "must meet both limits. Distances are gaps between cell boxes, and overlap on an axis "
        "counts as zero. The limits come from the starting layout and do not change if you "
        "resize the die.",
        "",
    ]


def _supplies(design: str, facts: dict, exact: bool) -> list[str]:
    units = facts["units_per_um"]
    layers = [row[0] for row in facts["layers"]]
    supplies = facts["supplies"]
    rails = "; ".join(
        f"{use} on {_names(n for n, u in supplies.items() if u == use)}"
        for use in ("POWER", "GROUND")
    )
    items = [f"Route exactly these supply nets, with these uses: {rails}."]
    if alternate := facts.get("alternate_supplies"):
        items[0] = (
            f"Route exactly one supply pair: {_names(supplies)}, or {_names(alternate)}. "
            "Do not mix them."
        )
    items += [
        "Delete any other net with use `POWER` or `GROUND`, even an empty one such as OpenROAD's "
        "`zero_` or `one_`, and tie constant inputs with tie cells.",
        "Route signal nets with ordinary wires. Signoff cannot measure special wires on a signal net, "
        f"so it rejects them{COVERED_PAD_WIRES if 'io_ring' in facts else ''}. A signal net or port "
        "that is only marked special counts as an ordinary one.",
        "Name each supply terminal after its net. Make it `INOUT` with use `POWER` or `GROUND`, "
        "and give it placed boxes on routing layers.",
        "Connect every supply pin of every cell. Well-bias pins may stay unconnected. Run "
        "`global_connect` after adding cells, because signoff does not do it for you.",
    ]
    if len(supplies) > 2:
        items.append(
            "Keep every existing cell on its current supply domain. Put new core cells on a "
            "domain that core cells already use."
        )
    if "io_ring" not in facts:
        items.append(
            "Find the highest layer that carries the rail's own wires. No pin or via pad of that "
            "rail may be on a higher layer. IR-drop signoff fails otherwise."
        )
        # The grader's IR-drop step puts its sources on the straps of this layer. A bare pin box is
        # not rejected by itself, but no source sits on it.
        items.append(
            "IR-drop signoff takes supply only from the rail's drawn straps on that highest layer, "
            "not from pin boxes. `pdngen` can leave a strap out where a pin box already exists, "
            "which can raise the measured drop. After running it, check that every pin box on that "
            "layer has a strap of the same net under it."
        )
    followpin = layers[facts["followpin_level"] - 1]
    stub = f"Supply-pin stubs of up to 1 µm at the die edge are allowed only on `{followpin}`."
    if followpin == "li1":
        # The grader takes the lowest abutting supply layer in any SKY130 cell LEF.
        stub += " A stub on `met1`, where the cell rails run, does not qualify."
        items.append(
            "Before any repair command, run `set_dont_use {sky130_fd_sc_hd__probe*}`. Repair can "
            "otherwise pick a probe cell as a buffer. The supply pins of "
            "`sky130_fd_sc_hd__probec_p_8` are on `met5` and miss the cell rails, so signoff rejects "
            "a layout where they stay unconnected."
        )
    items.append(stub)
    if overhang := max(facts.get("template_supply_overhang", {"": 0}).values()):
        start = (
            f"The supply pins in `{facts['starting_layout']['path']}` extend up to "
            f"{_microns(overhang, units)} µm past the die. The starting database has them trimmed to it."
        )
        items.append(
            f"{start} End every supply pin inside the die, or make every pin of a rail match the DEF."
            if exact
            else f"{start} End every supply pin inside the die. If you resize the die, they may "
            "extend at most 5 µm past it."
        )
        items.append(
            "Supply wires that extend past the die must keep their exact original boxes."
            if exact
            else "Supply wires that extend past the die must keep their exact original boxes. If you "
            "resize the die, end them at the new edge."
        )
    items += [
        "Keep different supply nets at least the layer's minimum spacing apart, measured corner "
        "to corner on diagonals.",
        "Keep power via cuts off the via-layer obstructions inside macros and library cells.",
        "Clear the old power grid before running `pdngen` again, or its vias stack up.",
    ]
    if design in IR_DROP_RULES:
        items.append(IR_DROP_RULES[design])
    if design in SUPPLY_RULES:
        items.append(SUPPLY_RULES[design])
    return ["## Supplies", "", *_bullets(*items)]


def _routing(facts: dict, limits: dict, policy: dict) -> list[str]:
    units = facts["units_per_um"]
    items = []
    if ranges := policy.get("routing_layers"):
        (low, high), (_, clock_high) = ranges["signal"], ranges["clock"]
        items.append(f"Route signal nets on `{low}` to `{high}` only.")
        clock = f"Route clock nets no higher than `{clock_high}`."
        if stubs := facts.get("clock_stub_limits"):
            lengths = _names_with_lengths(stubs, units)
            clock += (
                f" Clock metal below `{low}` must be a short pin connection: at most {lengths}, "
                "touching a pin and either a via up or a second pin. Pieces joined only through "
                "pins count as one. Only nets with use `CLOCK` that carry an SDC clock may do this."
            )
        items.append(clock)
    else:
        items.append(
            "Signoff does not limit which routing layers signals and clocks use. Any range set in "
            "the supplied recipe or database is a starting choice."
        )
    items += [
        "Signal wires must be orthogonal, with no zero-length or doubled-back segments and no "
        "wire end extending past the layer's normal extension: half the wire's width, or the LEF "
        "`WIREEXTENSION` if that is larger. Where a wire runs straight through a point, an extension "
        "there must be exactly half its width.",
        "At a bend, extend the wire by half its width so that its metal covers the outer corner. "
        "With a shorter extension, such as 0, the metal there can be narrower than the layer's "
        "minimum width, and signoff then rejects it. OpenROAD's own `check_drc` does not report "
        "this.",
        "`check_drc` checks the die in tiles and can miss a violation whose metal crosses a tile "
        "edge. Signoff also applies the LEF's minimum area, and its spacing beside wide metal or "
        "along long parallel runs, to the merged metal of each net. Meet these rules even where "
        "`check_drc` reports nothing.",
        "Keep every bend and end point of a signal wire, and the placement point and center of every "
        "via and patch, inside the die. Wire and via metal may cross the edge by at most half the "
        "layer's minimum width"
        f"{', apart from the original supply wires' if facts.get('template_supply_overhang') else ''}. "
        "After shrinking the die, remove or redraw what is left outside.",
        "Do not use the wire types `COVER`, `SHIELD` or `NOSHIELD`, or the net properties `XTALK` or "
        "`SHIELDNET`, on any net, apart from `COVER` supply wires already in the starting layout.",
        "Keep existing nondefault rules unchanged. A new rule may set one `WIDTH` and an optional "
        "`SPACING` per layer, plus `HARDSPACING`. Its width must be "
        f"1 to {limits['ndr_width_factor']} times the layer minimum, and its spacing at least "
        f"the minimum. Wire on a signal net may use at most {SIGNAL_WIDTH_FACTOR} times the "
        "minimum width.",
        "A via defined in the layout must join two adjacent routing layers, use LEF cut sizes, "
        "enclose every cut on both layers and be centered on its origin. Its metal must form one "
        "connected piece: rectangles on the same layer join where they overlap or share an edge, "
        "not where they meet only at a corner. On signal nets it may "
        f"have at most {limits['signal_via_cuts']} cuts and span at most one cut plus two cut "
        "pitches on each axis, with metal extending past the cuts by at most twice the "
        "layer's largest LEF enclosure or one minimum width, whichever is more. On supply nets, metal "
        "may always extend 16 cut pitches past the cuts. Neighboring cut rows or columns may be more than 4 cut "
        "pitches apart only on supply nets, and only if the cuts fill a complete grid with an even pitch in "
        "each direction. Do not redefine a LEF via.",
        "All placed via cuts on a layer, signal and power together, must meet the LEF cut spacing, "
        "including its adjacent-cut and array rules. Cuts must not overlap, except two identical "
        "vias of one supply net at exactly the same spot. On layers with power vias, this also covers the cuts inside library cells.",
        "Above and below each cut, the merged metal of its net must meet the LEF minimum enclosure, or "
        "cover the cut where the LEF sets no minimum.",
        "Routing tracks must use the layers below and cross the die. The step must be at least "
        "the layer's minimum width and at most the die span `S` on that axis. With step `p`, the "
        "count may be at most `max(floor(S/p) + 256, 2 * (floor(S/p) + 1))`.",
        "Keep the units, metal `FILLS` and special `COVER` shapes of the starting layout.",
        "Shapes of a signal net on one layer connect where they overlap or share an edge, not where "
        "they meet only at a corner. Where two parts of a net join without a common wire point, for "
        "example through a metal patch, the metal of a die pin or two wires that only overlap, a wire "
        "of that layer's default width must fit through the joining metal.",
        "Do not add regions, groups, scan chains or DEF property definitions. Delete temporary ones "
        "before writing `routed.odb`.",
    ]
    rows = [
        (name, _microns(width, units), _microns(spacing, units))
        for name, _level, width, spacing in facts["layers"]
    ]
    return [
        "## Routing",
        "",
        *_bullets(*items),
        *_table(("Layer", "Min width (µm)", "Min spacing (µm)"), rows),
    ]


def _names_with_lengths(lengths: dict[str, int], units: int) -> str:
    return " and ".join(f"{_microns(v, units)} µm on `{k}`" for k, v in lengths.items())


def _logic(design: str, facts: dict) -> list[str]:
    items = [
        f"Submit one flat block named `{facts['top']}`, with no child blocks.",
        "Use only letters, digits and `_ ! . $ / | : [ ] \\ -` in names. Avoid `//`, `/*` and a "
        "trailing backslash.",
        "Instance, net and port names must stay distinct from each other once backslashes are "
        "removed. A net may share its own port's name. Names such as `eco_buf_1` and `eco_net_1` "
        "are safe.",
        "Every register, latch and clock gate must match one in the supplied netlist. Keep their "
        "names, because a renamed one is accepted only if the logic feeding it identifies it.",
    ]
    items.append(
        "Keep every logic gate of the supplied netlist, even if nothing uses its output, and add no "
        "new logic beyond the edits the task instructions allow. Do not run "
        "`eliminate_dead_logic`, which removes unused gates."
    )
    items.append(
        "No net may have more than one always-on driver, even if nothing reads the net. Three-state "
        "and bidirectional outputs may share a net only as they do in the supplied netlist, or if "
        "their own inputs ensure that no two are ever enabled together. Do not tie an output to a "
        "constant or a supply net."
    )
    if design in LOGIC_RULES:
        items.append(LOGIC_RULES[design])
    if facts.get("feedback_loops"):
        items.append(
            "This design has combinational feedback loops, which the equivalence check cuts at "
            "gates and compares pin by pin. Keep every signal on the input pin it has in the "
            "supplied netlist, even where the gate treats its inputs the same. Do not clone or "
            "rename gates other than buffers, inverters and tie cells."
        )
    anchors = facts["timing_anchors"]
    if anchors["cells"]:
        items.append(
            f"The graded SDC names {anchors['cells']} cells. Do not remove or rename them; resizing "
            "is fine. Keep the logic of the combinational ones, and do not let them reach more "
            "timing endpoints than before."
        )
    if anchors["patterns"]:
        items.append(
            "Each of these SDC patterns must still match a cell, and no new cell may match one: "
            f"{_names(anchors['patterns'])}."
        )
    return ["## Logic and names", "", *_bullets(*items)]


def _timing(design: str, rcx: str) -> list[str]:
    items = [
        "Signoff reads the SDC, runs `set_propagated_clock [all_clocks]`, then reads the extracted "
        "SPEF. Do the same before checking timing locally.",
        "Signoff extracts with `define_process_corner -ext_model_index 0 X` and `extract_parasitics "
        f"-ext_model_file {rcx}`, with no other options. Estimated parasitics can hide violations.",
    ]
    if design in TIMING_RULES:
        items.append(TIMING_RULES[design])
    return ["## Timing", "", *_bullets(*items)]


def _policy_terms(facts: dict) -> list[str]:
    """What the fixed strings in closure-geometry.json mean. The grader requires them verbatim."""
    items = [
        "`grid`: the die and row origins use the manufacturing grid, and row steps use the site "
        "pitch. The die size need not be a multiple of the site.",
        "`continuous_m1_on_occupied_rows`: the rails are on the layer of this design's cell rails, "
        "whatever its name.",
    ]
    if "io_ring" in facts:
        items.append(
            "`io_ring.fixed_blocks`: it also lists the 30 SRAMs, but they may move and rotate. Only "
            "the three marking blocks are fixed to their corners."
        )
    return ["## Reading `closure-geometry.json`", "", *_bullets(*items)]


def _placement(facts: dict) -> list[str]:
    items = [
        "Place every cell inside the die. Put standard cells on a row and on its site grid.",
        "Filler cells are not required.",
    ]
    lines = ["## Placement", ""]
    macros = facts.get("macros")
    if not macros:
        return [*lines, *_bullets(*items)]
    items += [
        "Put macros on the manufacturing grid.",
        "Do not add, remove or replace macros. A cell whose LEF class is not `CORE` counts as one.",
        "Use only the macro orientations below. They follow the `SYMMETRY` in each LEF master and "
        "override the general `hard_macros` entry in `closure-geometry.json`.",
    ]
    rows = [
        (
            f"`{master}`",
            macro["count"],
            "all eight"
            if len(macro["orients"]) == 8
            else f"{', '.join(macro['orients'])} only",
        )
        for master, macro in macros.items()
    ]
    return [
        *lines,
        *_bullets(*items),
        *_table(("Macro master", "Count", "Accepted orientations"), rows),
    ]


def _io_ring(facts: dict, exact: bool) -> list[str]:
    ring = facts.get("io_ring")
    if not ring:
        return []
    units = facts["units_per_um"]
    band = _microns(ring["band"], units)
    pads = ring["supply_pads"]
    counts = " and ".join(f"{count} on `{net}`" for net, count in pads["count"].items())
    pins = " or ".join(f"`{pads['pins'][net]}`" for net in pads["count"])
    opening = f"{_microns(pads['opening_size'], units)} µm `{pads['opening_layer']}` square"
    if exact:
        items = ["Keep every pad and corner cell at its exact location and orientation."]
    else:
        items = [
            "Keep the four corner cells in their original corners and orientations. Their centers "
            "must form a rectangle aligned with the die.",
            "Keep each pad on its original edge, in the original order and strictly between the "
            "corner cells. It must face outward and may be mirrored along its edge.",
            f"Keep each pad's center within {_microns(ring['pad_center_tolerance'], units)} µm "
            "of the line through the two corner-cell centers on its edge.",
            "Keep these marking blocks at their original offset from the matching corner cell: "
            + ", ".join(f"`{name}` ({corner})" for name, corner in ring["markers"].items())
            + ".",
        ]
    items += [
        f"Keep core cells and macros out of the {band} µm band along each die edge, including "
        "the gaps between pads.",
        f"IR-drop sources are the supply pads ({counts}). A pad is a source only if special-net "
        "wire or via metal of its rail overlaps, with positive area, a LEF port of its supply pin "
        f"({pins}) on the same layer. Each source is at the center of the pad's bond opening, a "
        f"{opening}, and is 10 µm wide. {'' if exact else 'Sources move with their pads. '}A rail "
        "with no source fails. Resistance inside the I/O cells is not modelled.",
        "Every core cell and macro must have a metal path to a source pad, and so must all "
        "power-grid metal that touches its supply pins. The path may use special-net wires, vias "
        "and the supply pins of placed cells. Separate rectangles of one pin, such as the strips of "
        "an I/O filler or spacer cell, are not joined to each other, except on the supply pads. "
        "Submitted supply pin shapes do not count as metal.",
        "On these paths, shapes on the same layer join where they overlap or share an edge, not "
        "where they meet only at a corner. Do not draw diagonal special-net wires on "
        f"{' or '.join(f'`{net}`' for net in pads['count'])}.",
    ]
    return ["## I/O ring", "", *_bullets(*items)]


def render(
    task_id: str, design: str, facts: dict, limits: dict, policy: dict, rcx: str
) -> str:
    """Return the full text of one task's signoff-rules.md."""
    exact = policy["outline"] == "exact"
    lines = [
        "<!-- Generated by pd/scripts/signoff_rules.py. Do not edit. -->",
        "",
        f"# Signoff rules: {task_id}",
        "",
        "Signoff rejects a layout that breaks any of these conditions. They add to the rules in "
        f"the task instructions. 1 µm is {facts['units_per_um']} database units (DBU), and the "
        f"manufacturing grid is {_microns(facts['mfg_grid'], facts['units_per_um'])} µm.",
        "",
        *_signal_pins(facts, exact),
        *_io_ring(facts, exact),
        *_placement(facts),
        *_well_taps(facts),
        *_supplies(design, facts, exact),
        *_routing(facts, limits, policy),
        *_logic(design, facts),
        *_timing(design, rcx),
        *_policy_terms(facts),
    ]
    return "\n".join(lines).rstrip("\n") + "\n"


def _layout_sha256(task_dir: Path, relative: str) -> str | None:
    """Digest of a workspace file, from blobs.json when the file is not materialized in git."""
    path = f"{WORKSPACE}/{relative}"
    for entry in json.loads((task_dir / "blobs.json").read_text(encoding="utf-8"))["files"]:
        if entry["path"] == path:
            return entry["sha256"]
    file = task_dir / path
    return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else None


def _rcx_file(workspace: Path) -> str:
    """The OpenRCX rules file of signoff: the only one listed, or the nominal one."""
    files = set(re.findall(r'"([^"]*rcx[^"]*)"', (workspace / "objective.json").read_text("utf-8")))
    (file,) = files if len(files) == 1 else {name for name in files if name.endswith(".nom")}
    return file


def expected_text(task_dir: Path, design: str, facts: dict) -> str:
    policy = json.loads((task_dir / WORKSPACE / "closure-geometry.json").read_text("utf-8"))
    rcx = _rcx_file(task_dir / WORKSPACE)
    return render(task_dir.name, design, facts["designs"][design], facts["limits"], policy, rcx)


def check_task(task_dir: Path, design: str, facts: dict) -> list[str]:
    """Return what is wrong with one task's rules file, or an empty list."""
    if design not in facts["designs"]:
        return [f"signoff_facts.json has no entry for {design}"]
    problems = []
    layout = facts["designs"][design]["starting_layout"]
    if _layout_sha256(task_dir, layout["path"]) != layout["sha256"]:
        problems.append(
            f"starting layout {layout['path']} is not the one measured for signoff_facts.json"
        )
    path = task_dir / WORKSPACE / RULES_FILE
    if not path.is_file():
        problems.append(f"missing {RULES_FILE}; run pd/scripts/signoff_rules.py")
    elif path.read_text(encoding="utf-8") != expected_text(task_dir, design, facts):
        problems.append(f"stale {RULES_FILE}; run pd/scripts/signoff_rules.py")
    prompt = (task_dir / "instruction.md").read_text(encoding="utf-8")
    if prompt.count(POINTER) != 1:
        problems.append(f"instruction.md does not point to {RULES_FILE}")
    if TAP_LINE.findall(prompt) != [tap_sentence(facts["designs"][design])]:
        problems.append("instruction.md states the wrong well-tap limits")
    return problems


def write_task(task_dir: Path, design: str, facts: dict) -> None:
    text = expected_text(task_dir, design, facts)
    (task_dir / WORKSPACE / RULES_FILE).write_text(text, encoding="utf-8")
    prompt_path = task_dir / "instruction.md"
    prompt = prompt_path.read_text(encoding="utf-8")
    prompt_path.write_text(
        TAP_LINE.sub(lambda _: tap_sentence(facts["designs"][design]), prompt), encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--check", action="store_true", help="verify only, write nothing")
    args = parser.parse_args(argv)
    pd_dir = args.repo_root / "pd"
    facts = load_facts()
    tasks = json.loads((pd_dir / "index.json").read_text(encoding="utf-8"))["tasks"]
    failures = 0
    for row in tasks:
        task_dir = pd_dir / "tasks" / row["task_id"]
        if not args.check:
            write_task(task_dir, row["block_id"], facts)
        for problem in check_task(task_dir, row["block_id"], facts):
            failures += 1
            print(f"FAIL: {row['task_id']}: {problem}", file=sys.stderr)
    if failures:
        return 1
    print(f"OK: {len(tasks)} {RULES_FILE} files are current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
