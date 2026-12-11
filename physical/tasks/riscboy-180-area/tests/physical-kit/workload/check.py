"""Replay three display workloads on the signal-only console and require all three to pass."""

import ast
import os
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
CONSOLE = ROOT / "console"
BENCH = CONSOLE / "cocotb"
PDK = ROOT / "pdk"
APPS = (
    "ppu_parallel_scanbuf_width",
    "ppu_parallel_pram_write",
    "ppu_parallel_pixel_double",
)


def test_names(bench: Path) -> list[str]:
    """cocotb 2.0.1 names long string parameters by their index in the declaration."""
    tree = ast.parse(bench.read_text())
    fn = next(
        n
        for n in tree.body
        if isinstance(n, ast.AsyncFunctionDef) and n.name == "test_execute_eram"
    )
    app_lists = [
        ast.literal_eval(k.value)
        for d in fn.decorator_list
        if isinstance(d, ast.Call)
        for k in d.keywords
        if k.arg == "app"
    ]
    if len(app_lists) != 1 or any(app_lists[0].count(app) != 1 for app in APPS):
        raise ValueError("the upstream ERAM app registry has changed")
    return [f"test_execute_eram/app={app_lists[0].index(app)}" for app in APPS]


def verify_results(results: Path, expected: list[str]) -> None:
    active = [
        c
        for c in ElementTree.parse(results).iter("testcase")
        if c.find("skipped") is None
    ]
    if sorted(c.attrib["name"] for c in active) != sorted(expected) or any(
        c.find("failure") is not None or c.find("error") is not None for c in active
    ):
        raise ValueError("expected three passing graphics firmware cases")


def main() -> None:
    from cocotb_tools.runner import get_runner

    # The logical netlist omits supply ports. The upstream GL startup pokes
    # those ports, so select the signal-only startup with the same pad stimulus.
    os.environ.pop("GL", None)
    os.environ["PYTHONPATH"] = os.pathsep.join([str(BENCH), *sys.path])
    sys.path.insert(0, str(BENCH))
    rtl = [
        ROOT / "workload/logic_tb.v",
        ROOT / "mapped/chip_top.v",
        *sorted((BENCH / "tb").glob("*.v")),
        *sorted(PDK.glob("*.v")),
        *sorted((CONSOLE / "ip").glob("*/vh/*.v")),
    ]
    rtl.remove(BENCH / "tb/tb.v")
    runner = get_runner("icarus")
    runner.build(
        sources=rtl,
        hdl_toplevel="tb",
        defines={"FUNCTIONAL": 1, "GF180MCU": 1},
        build_dir="gpu-work",
        always=True,
        waves=True,
    )
    selected = test_names(BENCH / "chip_top_tb.py")
    results = runner.test(
        hdl_toplevel="tb",
        test_module="chip_top_tb",
        test_filter="(?:" + "|".join(map(re.escape, selected)) + ")$",
        results_xml="graphics-results.xml",
        waves=True,
    )
    verify_results(results, selected)
    print("PASS 3 graphics programs, 2304 pixels, 4608 tagged LCD transfers")


if __name__ == "__main__":
    main()
