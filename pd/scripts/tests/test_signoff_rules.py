"""Tests for pd/scripts/signoff_rules.py and its lint check."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "pd/scripts"))
import signoff_rules as rules  # noqa: E402

FACTS = rules.load_facts()
DESIGNS = FACTS["designs"]  # A release can leave designs out. Tests about a missing one are skipped.
TASKS = json.loads((REPO_ROOT / "pd/index.json").read_text(encoding="utf-8"))["tasks"]
TASKS_BY_DESIGN: dict[str, list[str]] = {}
for _row in TASKS:
    TASKS_BY_DESIGN.setdefault(_row["block_id"], []).append(_row["objective"])


def _design_objectives(design: str) -> list[str]:
    if design not in DESIGNS or design not in TASKS_BY_DESIGN:
        pytest.skip(f"{design} is not in this release")
    return TASKS_BY_DESIGN[design]


def _first_objective(
    design: str, preferred: tuple[str, ...] = ("edap", "area", "fmax", "power")
) -> str:
    present = _design_objectives(design)
    for goal in preferred:
        if goal in present:
            return goal
    return present[0]


def _text(design: str, objective: str) -> str:
    if design not in DESIGNS or objective not in TASKS_BY_DESIGN.get(design, ()):
        pytest.skip(f"{design}-{objective} is not in this release")
    task_dir = REPO_ROOT / "pd/tasks" / f"{design}-{objective}"
    return rules.expected_text(task_dir, design, FACTS)


@pytest.fixture
def task(tmp_path: Path) -> tuple[Path, dict]:
    """A copy of one task's rule inputs, with a small stand-in for the starting layout."""
    design = "coralnpu-scalar"
    objective = _first_objective(design)
    source = REPO_ROOT / "pd/tasks" / f"{design}-{objective}"
    task_dir = tmp_path / source.name
    workspace = task_dir / rules.WORKSPACE
    workspace.mkdir(parents=True)
    policies = (f"{rules.WORKSPACE}/{name}.json" for name in ("closure-geometry", "objective"))
    for name in ("instruction.md", *policies):
        (task_dir / name).write_bytes((source / name).read_bytes())
    facts = copy.deepcopy(FACTS)
    layout = facts["designs"][design]["starting_layout"]
    path = workspace / layout["path"]
    path.parent.mkdir(parents=True)
    path.write_bytes(b"layout")
    layout["sha256"] = hashlib.sha256(b"layout").hexdigest()
    (task_dir / "blobs.json").write_text('{"files": []}')
    rules.write_task(task_dir, design, facts)
    assert rules.check_task(task_dir, design, facts) == []
    return task_dir, facts


@pytest.mark.parametrize("row", TASKS, ids=lambda row: row["task_id"])
def test_repository_files_are_current(row: dict) -> None:
    task_dir = REPO_ROOT / "pd/tasks" / row["task_id"]
    assert rules.check_task(task_dir, row["block_id"], FACTS) == []


def test_missing_and_stale_files_are_reported(task: tuple[Path, dict]) -> None:
    task_dir, facts = task
    path = task_dir / rules.WORKSPACE / rules.RULES_FILE
    path.write_text(path.read_text() + "edited\n")
    assert rules.check_task(task_dir, "coralnpu-scalar", facts) == [
        "stale signoff-rules.md; run pd/scripts/signoff_rules.py"
    ]
    path.unlink()
    assert rules.check_task(task_dir, "coralnpu-scalar", facts) == [
        "missing signoff-rules.md; run pd/scripts/signoff_rules.py"
    ]


def test_changed_starting_layout_is_reported(task: tuple[Path, dict]) -> None:
    task_dir, facts = task
    layout = facts["designs"]["coralnpu-scalar"]["starting_layout"]["path"]
    (task_dir / rules.WORKSPACE / layout).write_bytes(b"new layout")
    assert any("not the one measured" in p for p in rules.check_task(task_dir, "coralnpu-scalar", facts))


def test_prompt_must_point_to_the_file_and_state_the_same_tap_limits(task: tuple[Path, dict]) -> None:
    task_dir, facts = task
    prompt = task_dir / "instruction.md"
    text = prompt.read_text()
    prompt.write_text(text.replace("15.795 µm", "99 µm").replace(rules.POINTER, ""))
    assert rules.check_task(task_dir, "coralnpu-scalar", facts) == [
        "instruction.md does not point to signoff-rules.md",
        "instruction.md states the wrong well-tap limits",
    ]
    rules.write_task(task_dir, "coralnpu-scalar", facts)
    assert rules.check_task(task_dir, "coralnpu-scalar", facts) == [
        "instruction.md does not point to signoff-rules.md"
    ]


@pytest.mark.parametrize(
    ("dbu", "units", "text"),
    [(302763, 2000, "151.3815"), (15795, 1000, "15.795"), (540, 1000, "0.54"), (10000, 2000, "5"), (0, 1000, "0")],
)
def test_microns_are_exact(dbu: int, units: int, text: str) -> None:
    assert rules._microns(dbu, units) == text


def test_tap_limits_are_stated_per_axis() -> None:
    text = _text("coralnpu-scalar", _first_objective("coralnpu-scalar"))
    assert "15.795 µm horizontally (15795 DBU) and 0.54 µm vertically (540 DBU)" in text
    assert "## Well taps" not in _text("tpu8x8", _first_objective("tpu8x8"))


def test_pin_rules_follow_the_outline_policy() -> None:
    assert "Max reach into die" in _text("xgcd-1024", "edap")
    for objective in ("fmax", "power"):
        if objective not in TASKS_BY_DESIGN.get("xgcd-1024", ()):
            continue
        text = _text("xgcd-1024", objective)
        assert "Keep every signal pin as it is" in text
        assert "Max reach into die" not in text


def test_supply_sources_are_the_pads_the_grid_reaches() -> None:
    for objective in _design_objectives("riscboy-180"):
        text = _text("riscboy-180", objective)
        assert "the supply pads (8 on `VDD` and 10 on `VSS`)" in text
        assert "a LEF port of its supply pin (`DVDD` or `DVSS`) on the same layer" in text
        assert "bond opening, a 25 µm `Metal5` square" in text
        assert "such as the strips of an I/O filler or spacer cell, are not joined" in text
        assert "Do not draw diagonal special-net wires on `VDD` or `VSS`." in text
        assert ("Sources move with their pads." in text) == (objective in {"area", "edap"})


def test_straps_not_pin_boxes_feed_a_design_without_pad_ring() -> None:
    checked: set[str] = set()
    for design in DESIGNS:
        for objective in TASKS_BY_DESIGN.get(design, ()):
            checked.add(design)
            supplies = _text(design, objective).split("## Supplies")[1].split("\n## ")[0]
            highest = supplies.find("Find the highest layer that carries the rail's own wires.")
            straps = supplies.find("supply only from the rail's drawn straps on that highest layer")
            # A pad ring is fed through its pads, which the I/O ring section covers.
            if design == "riscboy-180":
                assert (highest, straps) == (-1, -1)
            else:
                assert 0 <= highest < straps
                assert "every pin box on that layer has a strap of the same net under it" in supplies
    assert checked == set(TASKS_BY_DESIGN)
    assert checked


def test_special_wires_on_signal_nets_are_accepted_only_inside_a_port_pin() -> None:
    checked: set[str] = set()
    for design in DESIGNS:
        for objective in TASKS_BY_DESIGN.get(design, ()):
            checked.add(design)
            text = _text(design, objective)
            assert "Signoff cannot measure special wires on a signal net, so it rejects them" in text
            assert "only marked special counts as an ordinary one" in text
            assert "mark signal ports special" not in text
            covered = "inside one box of the net's own port pin on the same layer" in text
            assert covered == (design == "riscboy-180")
    assert checked == set(TASKS_BY_DESIGN)
    assert checked


def test_design_specific_rules_appear_only_where_they_apply() -> None:
    checked: set[str] = set()
    for design in DESIGNS:
        if design not in TASKS_BY_DESIGN:
            continue
        checked.add(design)
        text = _text(design, _first_objective(design))
        assert "All placed via cuts on a layer, signal and power together" in text
        assert "Cuts must not overlap, except two identical vias" in text
        assert "the LEF minimum enclosure" in text
        assert "Do not tie an output to a constant or a supply net." in text
        assert "Its metal must form one connected piece" in text
        assert "can miss a violation whose metal crosses a tile edge" in text
        assert "At a bend, extend the wire by half its width" in text
        assert "OpenROAD's own `check_drc` does not report this." in text
        assert ("Only nets with use `CLOCK` that carry an SDC clock may do this." in text) == ("clock_stub_limits" in DESIGNS[design])
        assert "Keep power via cuts off the via-layer obstructions" in text
        assert "must fit through the joining metal" in text and "Put at most one patch" not in text
        assert "`extract_parasitics -ext_model_file " in text
        assert "metal may always extend 16 cut pitches past the cuts" in text
        assert "on any net, apart from `COVER` supply wires" in text
        assert "Keep every bend and end point of a signal wire" in text
        assert "Delete any other net with use `POWER` or `GROUND`, even an empty one" in text
        assert "only if the cuts fill a complete grid" in text
        assert "Use only letters, digits and `_ ! . $ /" in text
        assert "No net may have more than one always-on driver" in text
        assert ("supplied `routes/pdn.tcl`" in text) == (design == "riscboy-180")
        assert ("combinational feedback loops" in text) == (design == "greyhound-efpga")
        assert ("## I/O ring" in text) == (design == "riscboy-180")
        assert ("may be on a higher layer" in text) == (design != "riscboy-180")
        assert ("supply domain" in text) == (design == "spectravel-spectrometer")
        assert ("must still match a cell" in text) == (design == "basilisk-digital")
        assert ("Do not remove or rename them" in text) == ("The graded SDC names" in text)
        assert ("The graded SDC names" in text) == (
            design in {"basilisk-digital", "riscboy-180", "xgcd-1024"}
        )
    assert checked == set(TASKS_BY_DESIGN)
    assert checked


def test_layer_limits_are_stated_exactly_where_signoff_enforces_them() -> None:
    for row in TASKS:
        text = _text(row["block_id"], row["objective"])
        policy = json.loads(
            (REPO_ROOT / "pd/tasks" / row["task_id"] / rules.WORKSPACE / "closure-geometry.json")
            .read_text(encoding="utf-8")
        )
        assert ("Signoff does not limit which routing layers" in text) != ("routing_layers" in policy)
        assert ("Route signal nets on" in text) == ("routing_layers" in policy)


def test_clock_slew_limit_matches_the_sdc() -> None:
    limits = {}
    for row in TASKS:
        workspace = REPO_ROOT / "pd/tasks" / row["task_id"] / rules.WORKSPACE
        objective = json.loads((workspace / "objective.json").read_text(encoding="utf-8"))
        for name in objective["inputs"]["timing_constraints"]:
            sdc = workspace / name
            if sdc.is_file() and "-clock_path" in (text := sdc.read_text(encoding="utf-8")):
                assert "set_units -time ns" in text
                cycle = float(re.search(r"^set clock_cycle (\S+)$", text, re.M)[1])
                share = float(re.search(r"^set maxTransition \[expr {\$clock_cycle\*(\S+)}\]$", text, re.M)[1])
                limits.setdefault(row["block_id"], set()).add(round(cycle * share * 1000))
    assert limits == {name: {30} for name in {"mempool-tile"} & DESIGNS.keys()}
    assert limits.keys() == rules.TIMING_RULES.keys() & DESIGNS.keys()
    assert "at most 30 ps" in _text("mempool-tile", _first_objective("mempool-tile", ("fmax", "edap")))
    assert "slew" not in _text("xgcd-1024", _first_objective("xgcd-1024", ("fmax", "edap")))


def test_overhanging_supply_pins_follow_the_outline_policy() -> None:
    resizable = _text(
        "spectravel-spectrometer",
        _first_objective("spectravel-spectrometer", ("edap", "area")),
    )
    texts = [resizable]
    fixed: str | None = None
    if "fmax" in TASKS_BY_DESIGN.get("spectravel-spectrometer", ()):
        fixed = _text("spectravel-spectrometer", "fmax")
        texts.append(fixed)
    for text in texts:
        assert "The supply pins in `geometry/initial.def` extend up to 42.88 µm past the die." in text
        assert "The starting database has them trimmed to it." in text
    assert "End every supply pin inside the die. If you resize the die" in resizable
    if fixed is not None:
        assert "or make every pin of a rail match the DEF" in fixed
    assert "past the die" not in _text("xgcd-1024", _first_objective("xgcd-1024"))


def test_macro_orientations_follow_lef_symmetry() -> None:
    fixed = {
        design
        for design, facts in DESIGNS.items()
        if any(m["orients"] == ["R0"] for m in facts.get("macros", {}).values())
    }
    assert fixed == {
        "basilisk-digital", "coralnpu-scalar", "microwatt-fp64", "nvdla-small",
        "opencores-vga-lcd", "riscboy-180", "verigpu-four-core",
    } & DESIGNS.keys()
    for design in fixed:
        goal = _first_objective(design)
        assert "`R0`" in (REPO_ROOT / f"pd/tasks/{design}-{goal}/instruction.md").read_text("utf-8")
    assert "| `Sram_512x128` | 1 | R0 only |" in _text(
        "coralnpu-scalar", _first_objective("coralnpu-scalar")
    )
    assert "all eight" in _text("cva6-core", _first_objective("cva6-core"))
    assert "override the general `hard_macros` entry" in _text(
        "cva6-core", _first_objective("cva6-core")
    )
