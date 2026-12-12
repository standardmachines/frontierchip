"""Command-driver judge workload for caliptra-p384 (ecc_top)."""

from __future__ import annotations

import importlib.util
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


def _patch_tb(source: str, period_ps: int, max_cycles: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    text = source
    text, n = re.subn(r"\bmodule\s+ecc_top_tb\b", "module tb", text, count=1)
    if n != 1:
        raise RuntimeError("failed to rename ecc_top_tb module")
    text, n = re.subn(
        r"ecc_top\s*#\(\s*\.AHB_DATA_WIDTH\(32\),\s*\.AHB_ADDR_WIDTH\(32\)\s*\)\s*dut\s*\(",
        "ecc_top dut (",
        text,
        count=1,
    )
    if n != 1:
        raise RuntimeError("failed to strip ecc_top parameters for gate netlist")
    cov = "ecc_top_cov_bind i_ecc_top_cov_bind();"
    if text.count(cov) != 1:
        raise RuntimeError("missing ecc_top_cov_bind in testbench")
    text = text.replace(cov, "")

    param_old = "  parameter CLK_HALF_PERIOD = 5;\n  parameter CLK_PERIOD      = 2 * CLK_HALF_PERIOD;"
    if text.count(param_old) != 1:
        raise RuntimeError("missing CLK_HALF_PERIOD parameter")
    text = text.replace(
        param_old,
        f"  localparam longint CLK_PERIOD = {period_ps};\n"
        f"  localparam longint CLK_HALF_LO = {half_lo};\n"
        f"  localparam longint CLK_HALF_HI = {half_hi};",
    )

    clk_old = "      #CLK_HALF_PERIOD;\n      clk_tb = !clk_tb;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing clk_gen body")
    text = text.replace(
        clk_old,
        "      #(CLK_HALF_LO); clk_tb = 1'b1;\n"
        "      #(CLK_HALF_HI); clk_tb = 1'b0;",
    )

    # Ensure clk_tb initializes to 0 at t=0 and VCD opens at t=0.
    text, n = re.subn(
        r"(\breg\s+clk_tb\s*;)",
        f"reg clk_tb = 1'b0;\n"
        f"  initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, tb.dut);\n"
        f"  end",
        text,
        count=1,
    )
    if n != 1:
        # Handle 'logic clk_tb;' or 'reg clk_tb = 0;'
        text, n = re.subn(
            r"(\b(?:reg|logic)\s+clk_tb(?:\s*=\s*[^;]+)?\s*;)",
            f"reg clk_tb = 1'b0;\n"
            f"  initial begin\n"
            f"    $dumpfile({json.dumps(str(trace_path))});\n"
            f"    $dumpvars(0, tb.dut);\n"
            f"  end",
            text,
            count=1,
        )
        if n != 1:
            raise RuntimeError("failed to locate clk_tb declaration")

    pass_old = (
        '$display("CALIPTRA_P384_PASS keypairs=2 signatures=2 verified=2 rejected=2 '
        'vault_words=24 interrupts=8 cycles=%0d", cycle_ctr);'
    )
    if text.count(pass_old) != 1:
        raise RuntimeError("missing CALIPTRA_P384_PASS display")
    text = text.replace(
        pass_old,
        '@(negedge clk_tb);\n'
        '    $display("CALIPTRA_P384_GATE_PASS cycles=%0d", cycle_ctr);\n'
        '    $display("FC_DURATION_PS=%0d", $time);',
    )

    timeout_old = "# (8000000 * CLK_PERIOD);"
    if text.count(timeout_old) == 1:
        text = text.replace(timeout_old, f"# (64'd{max_cycles} * CLK_PERIOD);")

    return "`timescale 1ps/1ps\n" + text


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    max_cycles = int(os.environ["FC_MAX_CYCLES"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    vector_path = kit_root / "rtl/src/ecc/tb/test_vectors/ecc_drbg_mbedtls.hex"
    spec = importlib.util.spec_from_file_location(
        "verify_vectors", kit_root / "workload/verify_vectors.py"
    )
    assert spec and spec.loader
    vv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vv)
    if vv.check(vector_path.read_bytes())["vectors"] != 10:
        raise RuntimeError("expected all ten published P-384 vectors")

    with tempfile.TemporaryDirectory(prefix="fc-caliptra-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        tb = work / "tb.sv"
        tb.write_text(
            _patch_tb(
                (kit_root / "workload/ecc_top_tb.sv").read_text(),
                period_ps,
                max_cycles,
                trace_path,
            )
        )
        mdir = work / "obj"
        subprocess.run(
            [
                "sh",
                "-c",
                'ulimit -s unlimited 2>/dev/null || ulimit -s 65520 2>/dev/null || true; exec "$@"',
                "sh",
                "verilator",
                "--binary",
                "--timing",
                "--trace", "--trace-underscore",
                "-fno-var-split",
                "--timescale",
                "1ps/1ps",
                "--top-module",
                "tb",
                "-Wno-fatal",
                "-j",
                "4",
                "--Mdir",
                str(mdir),
                "+incdir+" + str(kit_root / "rtl/src/integration/rtl/caliptra_reg"),
                str(kit_root / "rtl/src/keyvault/rtl/kv_defines_pkg.sv"),
                str(cells),
                str(netlist),
                str(tb),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            [str(mdir / "Vtb"), f"+ECC_TEST_VECTOR_FILE={vector_path}"],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0 or "CALIPTRA_P384_GATE_PASS" not in out:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"caliptra-p384 gate simulation failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from caliptra simulation")
        duration_ps = int(m.group(1))
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 8,
                "operations": 8,
                "duration_ps": duration_ps,
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
