"""Command-driver judge workload for microwatt-fp64 (microwatt)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BOARD_PASS = "PASS Microwatt booted, multiplied the GPIO operand, and verified SRAM readback"
HARD_MODELS = [
    "reference/microwatt/verilog/rtl/RAM32_1RW1R.v",
    "reference/microwatt/verilog/rtl/RAM512.v",
    "reference/microwatt/verilog/rtl/Microwatt_FP_DFFRFile.v",
    "reference/microwatt/verilog/rtl/multiply_add_64x64.v",
]


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_extra_cells(libs: list[str], shipped_cells: list[Path], work: Path) -> Path:
    """Emit Liberty fallback models only for SKY130 cells absent from the shipped cell directory."""
    defined: set[str] = set()
    for path in shipped_cells:
        defined.update(re.findall(r"(?m)^\s*module\s+([A-Za-z_]\w*)\b", path.read_text(errors="replace")))
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    for mod in sorted(defined):
        lines.append(f"delete {mod}")
    lines.append("write_verilog -noattr -norename cells_extra.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells_extra.v"


def _patch_service(source: str, ext_ps: int, jtag_ps: int, max_cycles: int, trace_path: Path) -> str:
    ext_lo = ext_ps // 2
    ext_hi = ext_ps - ext_lo
    jtag_lo = jtag_ps // 2
    jtag_hi = jtag_ps - jtag_lo
    t0 = min(ext_lo, jtag_lo)
    text = source.replace("`timescale 1ns/1ps", "`timescale 1ps/1ps")
    clk_old = "    always #5 clk = !clk;"
    if text.count(clk_old) != 1:
        raise RuntimeError("missing hardcoded #5 clock in service.sv")
    text = text.replace(
        clk_old,
        f"    reg jtag_clk = 1'b0;\n"
        f"    initial begin\n"
        f"        $dumpfile({json.dumps(str(trace_path))});\n"
        f"        $dumpvars(0, public_microwatt_service.dut);\n"
        f"    end\n"
        f"    initial begin\n"
        f"        #{t0};\n"
        f"        forever begin clk = 1'b1; #{ext_hi}; clk = 1'b0; #{ext_lo}; end\n"
        f"    end\n"
        f"    initial begin\n"
        f"        #{t0};\n"
        f"        forever begin jtag_clk = 1'b1; #{jtag_hi}; jtag_clk = 1'b0; #{jtag_lo}; end\n"
        f"    end",
    )
    # Drive jtag_tck continuously at jtag_ps with TMS=1 (Test-Logic-Reset).
    jtag_old = ".uart0_rxd(1'b1), .jtag_tck(1'b0), .jtag_tdi(1'b0),\n        .jtag_tms(1'b0), .jtag_trst(!reset_n),"
    if text.count(jtag_old) != 1:
        raise RuntimeError("missing jtag port bindings in service.sv")
    text = text.replace(
        jtag_old,
        ".uart0_rxd(1'b1), .jtag_tck(jtag_clk), .jtag_tdi(1'b0),\n        .jtag_tms(1'b1), .jtag_trst(!reset_n),",
    )
    text = text.replace("if (clocks > 150000)", f"if (clocks > {max_cycles})")
    pass_old = f'            $display("{BOARD_PASS}");\n            $finish;'
    if text.count(pass_old) != 1:
        raise RuntimeError("missing BOARD_PASS display in service.sv")
    text = text.replace(
        pass_old,
        f'            $display("{BOARD_PASS}");\n'
        f'            $display("FC_DURATION_PS=%0d", $time);\n'
        f"            $finish;",
    )
    return text


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    ext_ps = int(os.environ["FC_PERIOD_PS"])
    clock_periods = json.loads(os.environ["FC_CLOCK_PERIODS_JSON"])
    jtag_ps = int(clock_periods["jtag_tck"])
    max_cycles = int(os.environ["FC_MAX_CYCLES"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    image = (kit_root / "simulation/fp64.hex").read_bytes()
    nbytes = len(image.splitlines())
    shipped_cells = sorted((kit_root / "simulation/sky130_fd_sc_hd/cells").glob("*/*_[0-9]*.v"))

    with tempfile.TemporaryDirectory(prefix="fc-microwatt-") as tmp:
        work = Path(tmp)
        (work / "program.hex").write_bytes(image)
        extra_cells = _generate_extra_cells(libs, shipped_cells, work)
        tb = work / "service.sv"
        tb.write_text(
            _patch_service(
                (kit_root / "workload/service.sv").read_text(),
                ext_ps,
                jtag_ps,
                max_cycles,
                trace_path,
            )
        )
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-grelative-include",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-s",
                "public_microwatt_service",
                "-o",
                str(work / "service.vvp"),
                str(tb),
                str(netlist),
                *(str(p) for p in shipped_cells),
                str(extra_cells),
                *(str(kit_root / m) for m in HARD_MODELS),
            ],
            cwd=work,
            check=True,
        )
        proc = subprocess.run(
            ["vvp", str(work / "service.vvp"), "+operand=257", f"+bytes={nbytes}"],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0 or out.splitlines().count(BOARD_PASS) != 1:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"microwatt-fp64 firmware failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from microwatt simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 1,
                "programs": 1,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
