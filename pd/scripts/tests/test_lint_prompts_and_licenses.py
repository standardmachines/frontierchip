"""Tests for pd/scripts/lint_prompts_and_licenses.py."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
LINT_SCRIPT = REPO_ROOT / "pd/scripts/lint_prompts_and_licenses.py"

_SPEC = importlib.util.spec_from_file_location("lint_prompts_and_licenses", LINT_SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
lint_mod = importlib.util.module_from_spec(_SPEC)
sys.modules["lint_prompts_and_licenses"] = lint_mod
_SPEC.loader.exec_module(lint_mod)


def _make_single_block_repo(
    tmp_path: Path,
    *,
    block_id: str = "sample-block",
    pdk: str = "nangate45",
    objective: str = "edap",
    license_name: str = "Apache-2.0",
    license_full: str = "Apache-2.0",
    instruction: str,
    sdc_text: str,
    tech_libs: list[str] | None = None,
    extra_files: dict[str, str] | None = None,
    notices_text: str | None = None,
) -> Path:
    task_id = f"{block_id}-{objective}"
    pd_dir = tmp_path / "pd"
    task_dir = pd_dir / "tasks" / task_id
    ws_dir = task_dir / "environment/workspace"
    ws_dir.mkdir(parents=True)

    (task_dir / "instruction.md").write_text(instruction, encoding="utf-8")
    (ws_dir / "constraints.sdc").write_text(sdc_text, encoding="utf-8")
    (ws_dir / "objective.json").write_text(
        json.dumps(
            {
                "design_id": block_id,
                "platform": pdk,
                "objective": objective,
                "inputs": {
                    "timing_constraints": ["constraints.sdc"],
                    "technology": tech_libs or ["cells.lib"],
                },
            }
        ),
        encoding="utf-8",
    )
    (task_dir / "blobs.json").write_text(
        json.dumps({"schema_version": 1, "files": []}), encoding="utf-8"
    )
    for rel, content in (extra_files or {}).items():
        dst = ws_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8")

    (pd_dir / "index.json").write_text(
        json.dumps(
            {
                "blocks": [
                    {
                        "id": block_id,
                        "pdk": pdk,
                        "license": license_name,
                        "license_full": license_full,
                        "license_file": "LICENSE",
                    }
                ],
                "tasks": [
                    {
                        "task_id": task_id,
                        "block_id": block_id,
                        "objective": objective,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "THIRD_PARTY_NOTICES.md").write_text(
        notices_text
        or (
            f"# Notices\n`{block_id}`\n"
            "### Copyleft Corresponding Source\n"
            "`basilisk-digital` `streaming-gzip-compressor` `opencores-ethmac` "
            "`opencores-vga-lcd` `zipcpu-fft2048` `microwatt-fp64`\n"
        ),
        encoding="utf-8",
    )
    return tmp_path


def _filter_non_catalog(findings: list[lint_mod.Finding]) -> list[lint_mod.Finding]:
    return [f for f in findings if f.category != "catalog"]


def test_real_repo_passes() -> None:
    findings = lint_mod.lint_repo(REPO_ROOT)
    assert findings == [], "\n".join(str(f) for f in findings)


def test_detects_asap7_unit_contradiction(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="coralnpu-scalar",
        pdk="asap7",
        objective="area",
        instruction="`constraints.sdc` sets command units to ns and fF on `io_aclk`.",
        sdc_text="create_clock -name io_aclk -period 6000 [get_ports io_aclk]\n",
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any("command units to ns" in f.detail for f in findings)


def test_detects_missing_generated_clock_and_single_clock_claim(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="greyhound-efpga",
        pdk="ihp-sg13g2",
        objective="area",
        instruction="Single clock `UserCLK` runs at 20 ns.",
        sdc_text=(
            "create_clock -name UserCLK -period 20 [get_ports UserCLK]\n"
            "create_generated_clock -name config_strobe -source [get_ports UserCLK] "
            "-divide_by 1 -combinational [get_ports {FrameStrobe[*]}]\n"
        ),
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any("config_strobe" in f.detail for f in findings)
    assert any("Single clock" in f.detail for f in findings)


def test_detects_false_ideal_network_claim(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="vortex-simt",
        objective="area",
        instruction="Uses `clk` and `set_ideal_network` on `reset`.",
        sdc_text="create_clock -name clk -period 3.0 [get_ports clk]\n",
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any("set_ideal_network" in f.detail for f in findings)


def test_detects_mismatched_io_min_delays(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="fftgen-four-butterfly",
        objective="area",
        instruction=(
            "Clock `clk`. Inputs take 0.50 ns max / 0.25 ns min input delay; "
            "outputs take 0.50 ns max / -0.25 ns min output delay."
        ),
        sdc_text=(
            "create_clock -name clk -period 25 [get_ports clk]\n"
            "set_input_delay -clock clk -max 0.50 [all_inputs -no_clocks]\n"
            "set_input_delay -clock clk -min 0.10 [all_inputs -no_clocks]\n"
            "set_output_delay -clock clk -max 0.50 [all_outputs]\n"
            "set_output_delay -clock clk -min -0.10 [all_outputs]\n"
        ),
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert sum("contradicts SDC" in f.detail for f in findings) == 2


def test_detects_swapped_mempool_input_delay_claim(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="mempool-tile",
        objective="area",
        instruction=(
            "Clock `clk_i` (with `tcdm_master_*req_*_i` inputs keeping the 0 ns default)."
        ),
        sdc_text=(
            "create_clock -name clk_i -period 6 [get_ports clk_i]\n"
            "set_input_delay 2.55 -clock clk_i [get_ports -filter { name =~ tcdm_master_*req_*_i}]\n"
        ),
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any("tcdm_master_*req_*_i" in f.detail for f in findings)


def test_detects_basilisk_stale_rwds_edge_and_missing_false_path(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="basilisk-digital",
        pdk="ihp-sg13g2",
        objective="area",
        instruction=(
            "`clk_sys` and `clk_hyp_rwdsi` rising at 1.833 ns and falling at 7.333 ns at 25 ns."
        ),
        sdc_text=(
            "set TCK_SYS [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 25.0}]\n"
            "create_clock -name clk_sys -period $TCK_SYS [get_ports clk_i]\n"
            "create_clock -name clk_hyp_rwdsi -period $TCK_SYS [get_ports hyper_rwds_i]\n"
            "set_false_path -hold -from [get_ports jtag_trst_ni]\n"
        ),
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any("clk_hyp_rwdsi" in f.detail for f in findings)
    assert any("set_false_path" in f.detail for f in findings)


def test_detects_undisclosed_ff_corner(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        block_id="cva6-core",
        pdk="asap7",
        objective="area",
        instruction="Single clock `main_clk` at 1,500 ps.",
        sdc_text="create_clock -name main_clk -period 1500 [get_ports clk_i]\n",
        tech_libs=["lib/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib"],
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any(f.category == "corner" and "PVT_0P77V_0C" in f.detail for f in findings)


DISCLOSURE = (
    "Zero routing DRC means OpenROAD's `check_drc` finds no violations of the technology LEF "
    "rules. Timing is checked at one corner only (typical, 1.10 V, 25 °C), and signoff does not "
    "run device-level LVS, foundry DRC decks, or noise and crosstalk analysis."
)


@pytest.mark.parametrize(
    ("disclosure", "libs", "category"),
    [
        (DISCLOSURE, ["cells.lib"], None),
        ("", ["cells.lib"], "disclosure"),
        (DISCLOSURE + "\n\n" + DISCLOSURE, ["cells.lib"], "disclosure"),
        (DISCLOSURE.replace(" (typical, 1.10 V, 25 °C)", ""), ["cells.lib"], "disclosure"),
        (DISCLOSURE.replace("device-level LVS, ", ""), ["cells.lib"], "disclosure"),
        (DISCLOSURE.replace("typical", "fast"), ["cells.lib"], "corner"),
        (DISCLOSURE, ["cells_SIMPLE_FF_nldm.lib"], "corner"),
    ],
)
def test_signoff_disclosure(
    tmp_path: Path, disclosure: str, libs: list[str], category: str | None
) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps.\n\n{disclosure}\n",
        sdc_text="create_clock -name clk -period 1.0 [get_ports clk]\n",
        tech_libs=libs,
    )
    categories = {f.category for f in lint_mod.lint_repo(repo)} & {"disclosure", "corner"}
    assert (category in categories) if category else not categories


@pytest.mark.parametrize(
    ("note", "reported"),
    [("under consideration", True), ("with 0.95 early and 1.05 late derates", False)],
)
def test_timing_derates_must_be_disclosed(tmp_path: Path, note: str, reported: bool) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps {note}.\n\n{DISCLOSURE}\n",
        sdc_text=(
            "create_clock -name clk -period 1.0 [get_ports clk]\n"
            "set_timing_derate -early 0.95\nset_timing_derate -late 1.05\n"
        ),
    )
    findings = [f for f in lint_mod.lint_repo(repo) if f.category == "disclosure"]
    assert bool(findings) is reported


@pytest.mark.parametrize(
    ("direction", "note", "reported"),
    [
        ("output", "The SDC sets `max_fanout` to 10.", True),
        ("output", "Signoff applies the Liberty default of 8.", False),
        ("output", "Signoff applies the Liberty default of 80.", True),
        ("inout", "", False),
    ],
)
def test_liberty_fanout_default_must_be_stated(
    tmp_path: Path, direction: str, note: str, reported: bool
) -> None:
    liberty = f'  default_max_fanout : 8.0;\n  pin(Y) {{ direction : "{direction}"; }}\n'
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps. {note}\n",
        sdc_text="create_clock -name clk -period 1.0 [get_ports clk]\n",
        extra_files={"cells.lib": liberty},
    )
    findings = [f for f in lint_mod.lint_repo(repo) if f.category == "fanout"]
    assert bool(findings) is reported


@pytest.mark.parametrize(
    ("sdc", "note", "reported"),
    [
        ("set_load $::env(CAP) [all_outputs]", "", True),
        ("set_load $::env(CAP) [all_outputs]", "Source `routes/inputs.tcl` first.", False),
        ("# set_load $::env(CAP) [all_outputs]", "", False),
        ("if {[info exists ::env(CAP)]} { set_load $::env(CAP) [all_outputs] }", "", False),
    ],
)
def test_sdc_environment_must_be_explained(
    tmp_path: Path, sdc: str, note: str, reported: bool
) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps. {note}\n",
        sdc_text=f"create_clock -name clk -period 1.0 [get_ports clk]\n{sdc}\n",
    )
    findings = [f for f in lint_mod.lint_repo(repo) if f.category == "environment"]
    assert bool(findings) is reported


@pytest.mark.parametrize(
    ("opening", "reported"),
    [
        ("Deliver `routed.odb` passing DRC and FFT replay.", True),
        ("Deliver `routed.odb` passing DRC and SoftFloat checks.", True),
        ("Deliver `routed.odb` passing DRC and hosted FFT replay.", False),
        ("DRC must be clean. FFT replay runs only after submission.", False),
        ("Any clean period is valid; 5,000 ps is the replay period.", False),
        ("Pass IR-drop and connectivity checks.", False),
    ],
)
def test_opening_calls_workload_checks_hosted(
    tmp_path: Path, opening: str, reported: bool
) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"{opening}\n\nWork in `/workspace/x`. After replay, `clk` is checked.\n",
        sdc_text="create_clock -name clk -period 1.0 [get_ports clk]\n",
    )
    findings = [f for f in lint_mod.lint_repo(repo) if f.category == "opening"]
    assert bool(findings) is reported


@pytest.mark.parametrize(
    ("note", "reported"),
    [
        ("`make route` runs the flow.", True),
        ("`make route` runs the flow. Its layout may not pass signoff.", False),
        ("", False),
    ],
)
def test_supplied_route_must_be_called_a_starting_point(
    tmp_path: Path, note: str, reported: bool
) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps. {note}\n",
        sdc_text="create_clock -name clk -period 1.0 [get_ports clk]\n",
    )
    findings = [f for f in lint_mod.lint_repo(repo) if f.category == "route"]
    assert bool(findings) is reported


@pytest.mark.parametrize(
    ("path", "period", "note", "problem"),
    [
        ("timing/old.sdc", "2.0", "", "differs from the graded constraints"),
        ("timing/old.sdc", "2.0", "It does not read `timing/old.sdc`.", "differs from the graded"),
        ("timing/copy.sdc", "1.0", "", None),
        ("reference/up.sdc", "2.0", "", "signoff ignores reference/up.sdc"),
        ("reference/up.sdc", "2.0", "It does not read `reference/up.sdc`.", None),
    ],
)
@pytest.mark.parametrize("in_blobs", [False, True])
def test_extra_constraints_must_agree_with_the_graded_ones(
    tmp_path: Path, path: str, period: str, note: str, problem: str | None, in_blobs: bool
) -> None:
    sdc = "create_clock -name clk -period {} [get_ports clk]\n"
    repo = _make_single_block_repo(
        tmp_path,
        objective="area",
        instruction=f"Clock `clk` at 1000 ps. {note}\n",
        sdc_text=sdc.format("1.0"),
        extra_files={path: sdc.format(period)},
    )
    if in_blobs:
        task = repo / "pd/tasks/sample-block-area"
        extra = task / "environment/workspace" / path
        entry = {
            "path": f"environment/workspace/{path}",
            "sha256": hashlib.sha256(extra.read_bytes()).hexdigest(),
            "size": extra.stat().st_size,
        }
        (task / "blobs.json").write_text(json.dumps({"schema_version": 1, "files": [entry]}))
        extra.unlink()
    found = [f.detail for f in lint_mod.lint_repo(repo) if f.category == "constraints"]
    assert len(found) == (problem is not None)
    assert problem is None or problem in found[0]


def test_detects_uncapped_edap_formula(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path,
        objective="edap",
        instruction=(
            "Clock `clk`. The EDAP gain is `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)`."
        ),
        sdc_text="create_clock -name clk -period 10 [get_ports clk]\n",
    )
    findings = _filter_non_catalog(lint_mod.lint_repo(repo))
    assert any(f.category == "edap" and "uncapped" in f.detail for f in findings)
    assert any(f.category == "edap" and "missing capped" in f.detail for f in findings)


def test_detects_missing_lgpl21_and_gpl3_and_shl051_full_texts(tmp_path: Path) -> None:
    # Missing full LGPL-2.1 on opencores-ethmac
    r1 = _make_single_block_repo(
        tmp_path / "r1",
        block_id="opencores-ethmac",
        objective="area",
        license_name="LGPL-2.1-or-later",
        license_full="LGPL-2.1-or-later",
        instruction="Clock `wb_clk`.",
        sdc_text="create_clock -name wb_clk -period 2000 [get_ports wb_clk_i]\n",
        extra_files={"licenses/ethmac.txt": "short header only\n", "rtl/eth.v": "module eth; endmodule\n"},
    )
    f1 = _filter_non_catalog(lint_mod.lint_repo(r1))
    assert any("LGPL-2.1" in f.detail for f in f1)

    # Missing full GPL-3.0 on zipcpu-fft2048
    r2 = _make_single_block_repo(
        tmp_path / "r2",
        block_id="zipcpu-fft2048",
        objective="area",
        license_name="LGPL-3.0-or-later",
        license_full="LGPL-3.0-or-later",
        instruction="Clock `clk`.",
        sdc_text="create_clock -name clk -period 10 [get_ports i_clk]\n",
        extra_files={"LGPL-3.0.tex": "LGPL 3.0\n", "rtl/fftmain.v": "module fftmain; endmodule\n"},
    )
    f2 = _filter_non_catalog(lint_mod.lint_repo(r2))
    assert any("GPL-3.0" in f.detail for f in f2)

    # Missing explicit SHL-0.51.txt on cva6-core
    r3 = _make_single_block_repo(
        tmp_path / "r3",
        block_id="cva6-core",
        objective="area",
        license_name="SHL-0.51",
        license_full="SHL-0.51",
        instruction="Clock `main_clk`.",
        sdc_text="create_clock -name main_clk -period 1500 [get_ports clk_i]\n",
        extra_files={"licenses/Apache-2.0.txt": "Apache License Version 2.0 " + ("x" * 11_000)},
    )
    f3 = _filter_non_catalog(lint_mod.lint_repo(r3))
    assert any("SHL-0.51.txt" in f.detail for f in f3)


def test_v15_edap_only_catalog_check(tmp_path: Path) -> None:
    repo = _make_single_block_repo(
        tmp_path / "v15_ok",
        block_id="sample-block",
        objective="edap",
        instruction="Clock `clk`.",
        sdc_text="create_clock -name clk -period 10 [get_ports clk]\n",
    )
    (repo / "pd" / "RELEASE").write_text("1.5.0\n", encoding="utf-8")
    catalog_findings = [f for f in lint_mod.lint_repo(repo) if f.category == "catalog"]
    assert catalog_findings == []

    # v1.5 must still reject a non-edap task in the catalog.
    bad = _make_single_block_repo(
        tmp_path / "v15_area",
        block_id="sample-block",
        objective="area",
        instruction="Clock `clk`.",
        sdc_text="create_clock -name clk -period 10 [get_ports clk]\n",
    )
    (bad / "pd" / "RELEASE").write_text("1.5.0\n", encoding="utf-8")
    bad_catalog = [f for f in lint_mod.lint_repo(bad) if f.category == "catalog"]
    assert len(bad_catalog) == 1
    assert "1 task(s) (edap)" in bad_catalog[0].detail

    # Pre-v1.5 must still reject an EDAP-only catalog.
    old = _make_single_block_repo(
        tmp_path / "v12_edap",
        block_id="sample-block",
        objective="edap",
        instruction="Clock `clk`.",
        sdc_text="create_clock -name clk -period 10 [get_ports clk]\n",
    )
    (old / "pd" / "RELEASE").write_text("1.2.1\n", encoding="utf-8")
    old_catalog = [f for f in lint_mod.lint_repo(old) if f.category == "catalog"]
    assert len(old_catalog) == 1
    assert "4 task(s)" in old_catalog[0].detail

    # Malformed or unknown release must fail closed instead of silently falling back.
    (old / "pd" / "RELEASE").write_text("1.5.0-rc1\n", encoding="utf-8")
    malformed_catalog = [f for f in lint_mod.lint_repo(old) if f.category == "catalog"]
    assert any("unsupported or invalid release version" in f.detail for f in malformed_catalog)
