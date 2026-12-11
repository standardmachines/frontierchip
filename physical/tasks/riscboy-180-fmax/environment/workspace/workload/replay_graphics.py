"""Run the upstream RISCBoy graphics firmware tests with prebuilt ERAM images."""

from __future__ import annotations

import importlib.util
import os
import re
import struct
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cocotb.handle import HierarchyObject


# These files live in the private runner build directory shared by Python and vvp.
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
    endcase
end
"""


async def memory_command(dut: HierarchyObject, command: int) -> None:
    from cocotb.triggers import Timer

    dut.host_memory_op.value = command
    await Timer(1, "ps")
    dut.host_memory_op.value = 0
    await Timer(1, "ps")


async def load_eram(dut: HierarchyObject, firmware: Path) -> None:
    data = firmware.read_bytes()
    if not data or len(data) % 2:
        raise ValueError(f"expected a whole number of ERAM halfwords in {firmware}")
    Path("eram.memh").write_text(
        "".join(f"{w:04x}\n" for (w,) in struct.iter_unpack("<H", data))
    )
    dut.host_eram_words.value = len(data) // 2
    await memory_command(dut, 1)


async def read_lcd(dut: HierarchyObject) -> list[int]:
    capture = Path("lcd.capture")
    capture.unlink(missing_ok=True)
    await memory_command(dut, 2)
    count, *words = capture.read_text().splitlines()
    if int(count) != len(words):
        raise ValueError("incomplete HDL LCD capture")
    return [int(word, 16) for word in words]


def simulator_bench(upstream: Path, firmware: Path, target: Path) -> None:
    """Bind the source coroutine to the shipped firmware and external debug pins."""
    source = upstream.read_text()
    replacements = [
        ("import yaml\n", "from replay_graphics import load_eram, read_lcd\n"),
        (
            '        config = yaml.safe_load(open("../librelane/config.yaml"))',
            "        import yaml\n"
            '        config = yaml.safe_load(open("../librelane/config.yaml"))',
        ),
        (
            '    swtest_dir = Path(__file__).resolve().parent.parent / "software/tests/eram"\n'
            '    rc = subprocess.run(["make", "-C", swtest_dir, f"APP={app}"])\n'
            "    assert rc.returncode == 0\n"
            '    with open(swtest_dir / f"build/{app}.bin", "rb") as f:\n'
            "        prog_bytes = f.read()\n"
            '    cocotb.log.info(f"Program size = {len(prog_bytes)}")\n'
            '    prog_hwords = list(w[0] for w in struct.iter_unpack("<h", prog_bytes))\n'
            "    for i, hword in enumerate(prog_hwords):\n"
            "        dut.eram_u.mem[i].value = hword\n"
            "        dut.eram_u.mem[i].value = Release()\n\n"
            "    # Test pattern at start of flash\n"
            "    for i in range(256):\n"
            "        dut.flash_u.mem[i].value = i\n"
            "        dut.flash_u.mem[i].value = Release()",
            f'    await load_eram(dut, Path({str(firmware)!r}) / f"{{app}}.bin")',
        ),
        (
            "        lcd_capture_len = dut.lcd_byte_count.value\n"
            '        cocotb.log.info(f"Captured {lcd_capture_len} bytes from LCD output.")\n'
            "        lcd_capture = list(int(dut.lcd_capture_buffer[i].value) "
            "for i in range(lcd_capture_len))",
            "        lcd_capture = await read_lcd(dut)\n"
            '        cocotb.log.info(f"Captured {len(lcd_capture)} bytes from LCD output.")',
        ),
    ]
    for old, new in replacements:
        if source.count(old) != 1:
            raise ValueError("upstream RISCBoy testbench changed")
        source = source.replace(old, new)
    # Cocotb deposits on resolved I/O nets can be overwritten by the foundry pad
    # drivers. Drive explicit external pins; the bidirectional wire remains the
    # sampled signal. Ignore the idle/turnaround bits the protocol discards.
    for old, new in (
        ("dut.RSTn.value =", "dut.host_rst_n.value ="),
        ("dut.DCK.value =", "dut.host_dck.value ="),
        ("dut.DIO.value = Release()", 'dut.host_dio.value = "Z"'),
        ("dut.DIO.value =", "dut.host_dio.value ="),
        (
            "async def twd_shift_in(dut, n):",
            "async def twd_shift_in(dut, n, sample=True):",
        ),
        (
            "        accum = accum | ((int(dut.DIO.value) & 1) << bitidx)",
            "        if sample:\n            accum |= (int(dut.DIO.value) & 1) << bitidx",
        ),
        ("_ = await twd_shift_in(dut, 2)", "await twd_shift_in(dut, 2, sample=False)"),
        ("_ = await twd_shift_in(dut, 3)", "await twd_shift_in(dut, 3, sample=False)"),
        (
            "_ = await twd_shift_in(dut, 80)",
            "await twd_shift_in(dut, 80, sample=False)",
        ),
    ):
        if old not in source:
            raise ValueError(f"missing upstream TWD operation {old!r}")
        source = source.replace(old, new)
    target.write_text(source)


def run(public: Path, work: Path) -> None:
    from cocotb_tools.runner import get_runner

    # Share the exact case-selection and XML acceptance checks with the source port.
    spec = importlib.util.spec_from_file_location(
        "source_check", public / "workload/check.py"
    )
    assert spec and spec.loader
    source_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source_check)
    bench = public / "console/cocotb"
    selected = source_check.test_names(bench / "chip_top_tb.py")
    simulator_bench(
        bench / "chip_top_tb.py",
        public / "workload/firmware",
        work / "graphics_tests.py",
    )
    sys.path[:0] = [str(work), str(Path(__file__).resolve().parent)]
    os.environ.pop("GL", None)
    fixture = (public / "workload/logic_tb.v").read_text()
    if fixture.count("assign CLK = clk;") != 1:
        raise ValueError("upstream clock fixture changed")
    if fixture.count("endmodule") != 1:
        raise ValueError("upstream top-level module changed")
    fixture = fixture.replace("endmodule", HOST_MEMORY_IO + "\nendmodule")
    top = work / "fixture.v"
    top.write_text(
        fixture.replace(
            "assign CLK = clk;",
            """assign CLK = clk;
reg host_rst_n = 0, host_dck = 0, host_dio = 1'bz;
assign RSTn = host_rst_n;
assign DCK = host_dck;
assign DIO = host_dio;""",
        )
    )
    rtl = [
        top,
        public / "mapped/chip_top.v",
        *(p for p in sorted((bench / "tb").glob("*.v")) if p.name != "tb.v"),
        *sorted((public / "pdk").glob("*.v")),
        *sorted((public / "console/ip").glob("*/vh/*.v")),
    ]
    runner = get_runner("icarus")
    runner.build(
        sources=rtl,
        hdl_toplevel="tb",
        defines={"FUNCTIONAL": 1, "GF180MCU": 1},
        build_dir=work / "build",
        always=True,
        waves=False,
    )
    results = runner.test(
        hdl_toplevel="tb",
        test_module="graphics_tests",
        waves=False,
        test_filter="(?:" + "|".join(map(re.escape, selected)) + ")$",
        results_xml="graphics-results.xml",
    )
    source_check.verify_results(results, selected)
    print("PASS 3 graphics programs, 2304 pixels, 4608 tagged LCD transfers")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path.cwd(), Path(directory))
