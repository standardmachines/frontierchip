"""Tests for pd/scripts/lint_io_delays.py."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

PD_DIR = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "lint_io_delays", PD_DIR / "scripts/lint_io_delays.py"
)
assert _SPEC is not None and _SPEC.loader is not None
lint_mod = importlib.util.module_from_spec(_SPEC)
sys.modules["lint_io_delays"] = lint_mod
_SPEC.loader.exec_module(lint_mod)

PERIOD = (
    "set t [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)]"
    " ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 10}]\n"
    "create_clock -name clk -period $t [get_ports clk]\n"
    "create_clock -name aux -period 8 [get_ports aux]\n"
)
PROMPT = "I/O delays are 5% of the submitted period."


def _repo(tmp_path: Path, delays: str, *, edap: str | None = None, prompt: str = PROMPT) -> Path:
    """Write a one-block pd tree whose Fmax and EDAP SDCs carry the given delays."""
    tasks = []
    for objective, body in (("fmax", delays), ("edap", delays if edap is None else edap)):
        task = f"sample-{objective}"
        workspace = tmp_path / "tasks" / task / "environment/workspace"
        workspace.mkdir(parents=True)
        (workspace / "constraints.sdc").write_text(PERIOD + body)
        (workspace / "objective.json").write_text(
            json.dumps(
                {
                    "inputs": {"timing_constraints": ["constraints.sdc"]},
                    "operating_point": {"nominal_period_fs": 10_000_000},
                }
            )
        )
        (tmp_path / "tasks" / task / "instruction.md").write_text(prompt)
        tasks.append({"task_id": task, "block_id": "sample", "objective": objective})
    (tmp_path / "index.json").write_text(json.dumps({"tasks": tasks}))
    return tmp_path


@pytest.mark.parametrize(
    "delay",
    [
        "set_input_delay 0.5 -clock clk [all_inputs]",
        "set_input_delay -clock clk -max 0.5 [all_inputs]",
        "set_input_delay -clock [get_clocks {clk}] -min 0.1 [all_inputs]",
        "set_output_delay -clock clk -min -0.1 [all_outputs]",
        # A fixed part inside a max delay that otherwise scales still floors the period.
        "set_output_delay -clock clk -max [expr {0.5 * $t + 2}] [all_outputs]",
        "create_generated_clock -name gen -source [get_ports clk] -divide_by 1 [get_ports q]\n"
        "set_input_delay 0.5 -clock gen [get_ports d]",
    ],
)
def test_fixed_delay_on_a_scaling_clock_fails(tmp_path: Path, delay: str) -> None:
    findings = lint_mod.lint(_repo(tmp_path, delay + "\n"))
    assert any("sample-fmax: fixed I/O delay" in f for f in findings)
    assert any("sample-edap: fixed I/O delay" in f for f in findings)


@pytest.mark.parametrize(
    "delay",
    [
        "set_input_delay -clock clk -max [expr {$t * 0.05}] [all_inputs]",
        "set_input_delay 0 -clock clk [all_inputs]",
        "set_input_delay 0.5 -clock aux [get_ports b]",
        # A negative fixed part leaves more of the period to the block.
        "set_output_delay -clock clk -max [expr {$t * 0.05 - 0.1}] [all_outputs]",
    ],
)
def test_scaling_or_fixed_domain_delay_passes(tmp_path: Path, delay: str) -> None:
    assert lint_mod.lint(_repo(tmp_path, delay + "\n")) == []


def test_prompt_must_state_the_share(tmp_path: Path) -> None:
    delay = "set_input_delay -clock clk [expr {$t * 0.05}] [all_inputs]\n"
    findings = lint_mod.lint(_repo(tmp_path, delay, prompt="Inputs take 0.5 ns."))
    assert [f.split(": ", 1)[1] for f in findings] == [
        "instruction.md does not state the 5% max I/O delay share"
    ] * 2


@pytest.mark.parametrize("text", ["5% of the period", "`0.05x` period", "`0.05 * t`"])
def test_prompt_share_forms(tmp_path: Path, text: str) -> None:
    delay = "set_input_delay -clock clk [expr {$t * 0.05}] [all_inputs]\n"
    assert lint_mod.lint(_repo(tmp_path, delay, prompt=text)) == []


def test_objectives_must_share_constraints(tmp_path: Path) -> None:
    delay = "set_input_delay -clock clk [expr {$t * 0.05}] [all_inputs]\n"
    findings = lint_mod.lint(_repo(tmp_path, delay, edap=delay + "# note\n"))
    assert findings == ["sample: Fmax and EDAP use different SDCs"]


def test_invalid_sdc_is_reported(tmp_path: Path) -> None:
    findings = lint_mod.lint(_repo(tmp_path, "not_a_command 1\n"))
    assert len(findings) == 2 and all("did not evaluate" in f for f in findings)


def test_released_tasks_pass() -> None:
    assert lint_mod.lint(PD_DIR) == []


def test_v15_edap_only_passes_and_rejects_missing_or_empty(tmp_path: Path) -> None:
    delay = "set_input_delay -clock clk -max [expr {$t * 0.05}] [all_inputs]\n"
    v15_dir = tmp_path / "v15_edap_only"
    workspace = v15_dir / "tasks" / "sample-edap" / "environment/workspace"
    workspace.mkdir(parents=True)
    (workspace / "constraints.sdc").write_text(PERIOD + delay)
    (workspace / "objective.json").write_text(
        json.dumps(
            {
                "inputs": {"timing_constraints": ["constraints.sdc"]},
                "operating_point": {"nominal_period_fs": 10_000_000},
            }
        )
    )
    (v15_dir / "tasks" / "sample-edap" / "instruction.md").write_text(PROMPT)
    (v15_dir / "RELEASE").write_text("1.5.0\n")
    (v15_dir / "index.json").write_text(
        json.dumps(
            {
                "release": "1.5.0",
                "tasks": [{"task_id": "sample-edap", "block_id": "sample", "objective": "edap"}],
            }
        )
    )
    assert lint_mod.lint(v15_dir) == []

    # Pre-v1.5 release with only EDAP must fail closed.
    (v15_dir / "RELEASE").write_text("1.2.1\n")
    findings_v12 = lint_mod.lint(v15_dir)
    assert any("expected variable-period objectives ['edap', 'fmax']" in f for f in findings_v12)

    # Empty variable-period task set must never pass vacuously.
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    (empty_dir / "index.json").write_text(json.dumps({"tasks": []}))
    assert any("no Fmax or EDAP tasks" in f for f in lint_mod.lint(empty_dir))
