"""Command-driver judge workload for riscboy-180 (chip_top, cocotb + Icarus)."""

from __future__ import annotations

import json
import os
import re
import struct
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

APPS = (
    "ppu_parallel_scanbuf_width",
    "ppu_parallel_pram_write",
    "ppu_parallel_pixel_double",
)
PASS_MSG = "PASS 3 graphics programs, 2304 pixels, 4608 tagged LCD transfers"

HOST_MEMORY_IO = """
reg [1:0] host_memory_op = 0;
integer host_eram_words = 0;
always @(host_memory_op) begin : host_memory
    integer i, fd;
    case (host_memory_op)
        1: begin
            if (host_eram_words <= 0 || host_eram_words > (1 << N_SRAM_A))
                $fatal(1, "ERAM image exceeds SRAM bounds");
            $readmemh("eram.memh", eram_u.mem, 0, host_eram_words - 1);
            for (i = 0; i < 256; i = i + 1)
                flash_u.mem[i] = i;
        end
        2: begin
            if (lcd_byte_count < 0 || lcd_byte_count > $size(lcd_capture_buffer))
                $fatal(1, "LCD capture exceeds buffer bounds");
            fd = $fopen("lcd.capture", "w");
            if (!fd) $fatal(1, "Cannot open LCD capture file");
            $fdisplay(fd, "%0d", lcd_byte_count);
            for (i = 0; i < lcd_byte_count; i = i + 1)
                $fdisplay(fd, "%03h", lcd_capture_buffer[i]);
            $fclose(fd);
        end
        3: begin
            fd = $fopen("duration_ps.txt", "w");
            if (!fd) $fatal(1, "Cannot open duration file");
            $fdisplay(fd, "%0d", $time);
            $fclose(fd);
        end
    endcase
end
"""


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _build_fixture(logic_tb: str, clk_ps: int, dck_ps: int, trace_path: Path) -> str:
    clk_lo = clk_ps // 2
    clk_hi = clk_ps - clk_lo
    dck_lo = dck_ps // 2
    dck_hi = dck_ps - dck_lo
    t0 = min(clk_lo, dck_lo)

    text = logic_tb.replace("`timescale 1ns/1ps", "`timescale 1ps/1ps")
    old_clk = (
        "reg clk_running = 1'b0;\n"
        "reg clk = 1'b0;\n"
        "localparam CLK_PERIOD = 1000.0 / 24;\n"
        "initial begin\n"
        "\twhile (1) begin\n"
        "\t\t#(CLK_PERIOD * 0.5);\n"
        "\t\tclk = 1'b0;\n"
        "\t\t#(CLK_PERIOD * 0.5);\n"
        "\t\tclk = clk_running;\n"
        "\tend\n"
        "end\n"
        "assign CLK = clk;"
    )
    if text.count(old_clk) != 1:
        raise RuntimeError("unexpected clock generator in workload/logic_tb.v")
    new_clk = (
        f"reg clk_running = 1'b1;\n"
        f"reg clk = 1'b0;\n"
        f"reg host_rst_n = 1'b0, host_dck = 1'b0, host_dio = 1'b0;\n"
        f"initial begin\n"
        f"    $dumpfile({json.dumps(str(trace_path))});\n"
        f"    $dumpvars(0, tb.chip_u);\n"
        f"end\n"
        f"initial begin\n"
        f"    #{t0};\n"
        f"    forever begin clk = 1'b1; #{clk_hi}; clk = 1'b0; #{clk_lo}; end\n"
        f"end\n"
        f"initial begin\n"
        f"    #{t0};\n"
        f"    forever begin host_dck = 1'b1; #{dck_hi}; host_dck = 1'b0; #{dck_lo}; end\n"
        f"end\n"
        f"assign CLK = clk;\n"
        f"assign RSTn = host_rst_n;\n"
        f"assign DCK = host_dck;\n"
        f"assign DIO = host_dio;"
    )
    text = text.replace(old_clk, new_clk)
    if text.count("endmodule") != 1:
        raise RuntimeError("unexpected endmodule in workload/logic_tb.v")
    return text.replace("endmodule", HOST_MEMORY_IO + "\nendmodule")


def _build_cocotb_module(upstream: Path, firmware: Path, target: Path, dck_ps: int) -> None:
    source = upstream.read_text()
    # Replace upstream helper imports & firmware/LCD access just like replay_graphics.py.
    source = source.replace(
        "import yaml\n",
        "from replay_graphics import load_eram, read_lcd, memory_command\n",
        1,
    )
    source = source.replace(
        '        config = yaml.safe_load(open("../librelane/config.yaml"))',
        '        import yaml\n        config = yaml.safe_load(open("../librelane/config.yaml"))',
        1,
    )
    # Replace start_up so CLK and DCK remain continuously running without any gaps.
    old_startup = (
        "async def start_up(dut):\n"
        "    if gl:\n"
        "        dut.chip_u.VDD.value = 1\n"
        "        dut.chip_u.VSS.value = 0\n"
        "    dut.RSTn.value = 0\n"
        "    dut.clk_running.value = 0\n"
        '    await Timer(1, "us")\n'
        "    dut.clk_running.value = 1\n"
        '    await Timer(1, "us")\n'
        "    dut.RSTn.value = 1"
    )
    if source.count(old_startup) != 1:
        raise RuntimeError("unexpected start_up in chip_top_tb.py")
    new_startup = (
        "async def start_up(dut):\n"
        "    dut.host_dio.value = 0\n"
        "    dut.host_rst_n.value = 0\n"
        "    await ClockCycles(dut.CLK, 24)\n"
        "    dut.host_rst_n.value = 1\n"
        "    await FallingEdge(dut.DCK)"
    )
    source = source.replace(old_startup, new_startup)

    # Synchronize twd_shift_out and twd_shift_in to the free-running DCK clock.
    old_twd = (
        "async def twd_shift_out(dut, bits, n):\n"
        "    if n % 8 != 0:\n"
        "        bits = bits << (8 - n)\n"
        "    for i in range(n):\n"
        "        bitidx = i ^ 0x7\n"
        "        dut.DIO.value = (bits >> bitidx) & 1\n"
        '        await Timer(TWD_PERIOD / 2, "ns")\n'
        "        dut.DCK.value = 1\n"
        '        await Timer(TWD_PERIOD / 2, "ns")\n'
        "        dut.DCK.value = 0\n"
        "\n"
        "async def twd_shift_in(dut, n):\n"
        "    accum = 0\n"
        "    dut.DIO.value = Release()\n"
        "    for i in range(n):\n"
        "        bitidx = i ^ 0x7\n"
        "        accum = accum | ((int(dut.DIO.value) & 1) << bitidx)\n"
        '        await Timer(TWD_PERIOD / 2, "ns")\n'
        "        dut.DCK.value = 1\n"
        '        await Timer(TWD_PERIOD / 2, "ns")\n'
        "        dut.DCK.value = 0\n"
        "    if n % 8 != 0:\n"
        "        accum = accum >> (8 - n)\n"
        "    return accum"
    )
    if source.count(old_twd) != 1:
        raise RuntimeError("unexpected twd_shift_out/in in chip_top_tb.py")
    sample_wait_ps = max(1, dck_ps // 4)
    new_twd = (
        "async def twd_shift_out(dut, bits, n):\n"
        "    if n % 8 != 0:\n"
        "        bits = bits << (8 - n)\n"
        "    for i in range(n):\n"
        "        bitidx = i ^ 0x7\n"
        "        dut.host_dio.value = (bits >> bitidx) & 1\n"
        "        await RisingEdge(dut.DCK)\n"
        "        await FallingEdge(dut.DCK)\n"
        "    dut.host_dio.value = 0\n"
        "\n"
        "async def twd_shift_in(dut, n, sample=True):\n"
        "    accum = 0\n"
        '    dut.host_dio.value = "Z"\n'
        "    for i in range(n):\n"
        "        bitidx = i ^ 0x7\n"
        f'        await Timer({sample_wait_ps}, "ps")\n'
        "        if sample:\n"
        "            accum |= (int(dut.DIO.value) & 1) << bitidx\n"
        "        await RisingEdge(dut.DCK)\n"
        "        await FallingEdge(dut.DCK)\n"
        "    dut.host_dio.value = 0\n"
        "    if n % 8 != 0:\n"
        "        accum = accum >> (8 - n)\n"
        "    return accum"
    )
    source = source.replace(old_twd, new_twd)
    for old, new in (
        ("_ = await twd_shift_in(dut, 2)", "await twd_shift_in(dut, 2, sample=False)"),
        ("_ = await twd_shift_in(dut, 3)", "await twd_shift_in(dut, 3, sample=False)"),
        ("_ = await twd_shift_in(dut, 80)", "await twd_shift_in(dut, 80, sample=False)"),
    ):
        source = source.replace(old, new)

    # Append a unified single-session test that executes all 3 graphics apps inside one VCD.
    source += f"""

@cocotb.test()
async def test_judge_graphics_all(dut):
    firmware_dir = Path({str(firmware)!r})
    for app in {APPS!r}:
        await load_eram(dut, firmware_dir / f"{{app}}.bin")
        dut.lcd_bus_width.value = 1
        dut.lcd_capture_enable.value = 0
        await start_up(dut)
        await twd_connect(dut)
        dut.lcd_capture_enable.value = 1
        dut.lcd_bus_width.value = 1
        await rvdebug_init(dut)
        await rvdebug_halt(dut)
        await rvdebug_put_gpr(dut, 8, 0)
        await rvdebug_put_csr(dut, CSR_DPC, ERAM_BASE)
        await rvdebug_resume(dut)
        vuart_stdout = []
        while len(vuart_stdout) < 6 or "".join(vuart_stdout[-6:]) not in ("!TPASS", "!TFAIL"):
            c = await twd_vuart_getchar(dut, max_poll=200)
            if c is None:
                break
            vuart_stdout.append(chr(c))
        text = "".join(vuart_stdout)
        assert text.endswith("!TPASS"), f"{{app}} failed: {{text!r}}"
        lcd_capture = await read_lcd(dut)
        assert lcd_capture == expected_lcd_capture[app], f"{{app}} LCD mismatch"
    await FallingEdge(dut.CLK)
    await memory_command(dut, 3)
"""
    target.write_text(source)


def main() -> int:
    from cocotb_tools.runner import get_runner

    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    clk_ps = int(os.environ["FC_PERIOD_PS"])
    clock_periods = json.loads(os.environ["FC_CLOCK_PERIODS_JSON"])
    dck_ps = int(clock_periods["dck"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    bench = kit_root / "console/cocotb"
    with tempfile.TemporaryDirectory(prefix="fc-riscboy-") as tmp:
        work = Path(tmp)
        _build_cocotb_module(
            bench / "chip_top_tb.py",
            kit_root / "workload/firmware",
            work / "judge_graphics_tests.py",
            dck_ps,
        )
        top = work / "fixture.v"
        top.write_text(
            _build_fixture((kit_root / "workload/logic_tb.v").read_text(), clk_ps, dck_ps, trace_path)
        )
        rtl = [
            top,
            netlist.resolve(strict=True),
            *(p for p in sorted((bench / "tb").glob("*.v")) if p.name != "tb.v"),
            *sorted((kit_root / "pdk").glob("*.v")),
            *sorted((kit_root / "console/ip").glob("*/vh/*.v")),
        ]
        sys.path[:0] = [str(work), str(kit_root / "workload")]
        os.environ.pop("GL", None)
        runner = get_runner("icarus")
        runner.build(
            sources=rtl,
            hdl_toplevel="tb",
            defines={"FUNCTIONAL": 1, "GF180MCU": 1},
            build_dir=work / "build",
            always=True,
            waves=False,
        )
        results_xml = work / "build/graphics-results.xml"
        runner.test(
            hdl_toplevel="tb",
            test_module="judge_graphics_tests",
            waves=False,
            test_filter=r"test_judge_graphics_all$",
            results_xml=str(results_xml),
        )
        tree = ElementTree.parse(results_xml)
        cases = list(tree.iter("testcase"))
        if len(cases) != 1 or any(
            c.find("failure") is not None or c.find("error") is not None for c in cases
        ):
            _write_completion(
                completion_path,
                {"status": "fail", "reason": "riscboy-180 graphics cocotb check failed"},
            )
            return 1
        dur_file = work / "build/duration_ps.txt"
        if not dur_file.is_file():
            dur_file = Path("duration_ps.txt")
        duration_ps = int(dur_file.read_text().strip())
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 2304,
                "programs": 3,
                "pixels": 2304,
                "duration_ps": duration_ps,
                "stdout": PASS_MSG,
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
