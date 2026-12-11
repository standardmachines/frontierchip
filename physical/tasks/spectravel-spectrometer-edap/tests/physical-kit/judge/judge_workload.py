"""Command-driver judge workload for spectravel-spectrometer (user_project_wrapper)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_cells(libs: list[str], work: Path) -> Path:
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    lines.append("write_verilog -noattr -norename cells.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells.v"


def _strip_cell_power_pins(netlist: Path, work: Path) -> Path:
    """Strip cell-level SKY130 supply port connections if present (e.g. mapped netlist)."""
    raw = netlist.read_text(errors="replace")
    if ".VPWR(" not in raw and ".VGND(" not in raw and ".VPB(" not in raw and ".VNB(" not in raw:
        return netlist
    cleaned = re.sub(r",?\s*\.(?:VGND|VNB|VPB|VPWR)\s*\([^)]*\)", "", raw)
    cleaned = re.sub(r"\(\s*,", "(", cleaned)
    out = work / "netlist_sig.v"
    out.write_text(cleaned)
    return out


def _patch_tb(source: str, period_ps: int, max_cycles: int, trace_path: Path, kit_root: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    text = source.replace("`timescale 1ns/1ps", "`timescale 1ps/1ps")
    clk_old = "  always #25 clk = !clk;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing hardcoded #25 clock in spectrum_burst.sv")
    text = text.replace(
        clk_old,
        f"  always begin #{half_lo} clk = 1'b1; #{half_hi} clk = 1'b0; end\n"
        f"  initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, spectrum_replay.dut);\n"
        f"  end",
    )
    text = text.replace('"workload/input.txt"', json.dumps(str(kit_root / "workload/input.txt")))
    text = text.replace('"workload/GoldenData.txt"', json.dumps(str(kit_root / "workload/GoldenData.txt")))
    text = text.replace("repeat (30000) @(posedge clk);", f"repeat ({max_cycles}) @(posedge clk);")
    # Remove power ports from user_project_wrapper instantiation only if routed.v omits them.
    done_old = '        $display("SPECTRAVEL_COMPLETE 128");\n        $finish;'
    if text.count(done_old) != 1:
        raise RuntimeError("missing SPECTRAVEL_COMPLETE 128 in spectrum_burst.sv")
    text = text.replace(
        done_old,
        '        $display("SPECTRAVEL_COMPLETE 128");\n'
        "        @(negedge clk);\n"
        '        $display("FC_DURATION_PS=%0d", $time);\n'
        "        $finish;",
    )
    return text


def _check_words(log: str, expected: list[int]) -> None:
    if len(expected) != 128:
        raise ValueError("expected 128 spectrum words")
    records = [s for s in log.splitlines() if s.startswith("SPECTRAVEL_")]
    if len(records) != 129 or records[-1] != "SPECTRAVEL_COMPLETE 128":
        raise ValueError("missing or extra spectrum observations")
    for i, (s, want) in enumerate(zip(records[:128], expected, strict=True)):
        word = re.fullmatch(r"SPECTRAVEL_WORD (0|[1-9][0-9]*) ([0-9a-fA-F]{4})", s)
        if not word or int(word[1]) != i or int(word[2], 16) != want:
            raise ValueError(f"mismatched spectrum word at bin {i}")


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    max_cycles = int(os.environ["FC_MAX_CYCLES"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    expected = [int(s, 16) for s in (kit_root / "workload/GoldenData.txt").read_text().split()]
    with tempfile.TemporaryDirectory(prefix="fc-spectravel-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        sig_netlist = _strip_cell_power_pins(netlist, work)
        tb_src = _patch_tb(
            (kit_root / "workload/spectrum_burst.sv").read_text(),
            period_ps,
            max_cycles,
            trace_path,
            kit_root,
        )
        # If routed.v's top module header lacks vccd1/vssd1 supply ports, drop them from instantiation.
        head = sig_netlist.read_text(errors="replace")[:50000]
        if not re.search(r"\bvccd1\b", head):
            tb_src = re.sub(
                r",\s*\.v(?:cc|dd|ss)[da][12]\([^)]*\)",
                "",
                tb_src,
            )
        tb = work / "tb.sv"
        tb.write_text(tb_src)
        exe = work / "spectrum.vvp"
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-I",
                str(kit_root / "workload"),
                "-s",
                "spectrum_replay",
                "-o",
                str(exe),
                str(cells),
                str(sig_netlist),
                str(tb),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            ["vvp", str(exe)],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        try:
            if proc.returncode != 0:
                raise ValueError(f"spectravel simulation exited {proc.returncode}")
            _check_words(out, expected)
        except ValueError as exc:
            _write_completion(
                completion_path,
                {"status": "fail", "reason": str(exc), "stdout": out[-2000:]},
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from spectravel simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 1,
                "bins": 128,
                "duration_ps": int(m.group(1)),
                "stdout": "SPECTRAVEL_COMPLETE 128",
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
