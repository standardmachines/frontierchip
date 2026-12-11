"""Execute Greyhound's published RV32 SRAM program with its live gate-level MMIO bus."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from unicorn import (
    UC_ARCH_RISCV,
    UC_HOOK_MEM_READ,
    UC_HOOK_MEM_WRITE,
    UC_MODE_RISCV32,
    Uc,
)

ROOT = Path(__file__).resolve().parent.parent
BUS = 0x50000000
UART = 0x30000000
CONFIG = 0x40000000
RIS = 65288  # EF_UART register offsets from EF_UART_regs.h.


class PeripheralBus(Protocol):
    """Issue one checked memory transaction to the programmed fabric."""

    def __call__(
        self, wr: int, addr: int, data: int, allow_unknown: bool = False
    ) -> int | None: ...


def require(ok: object, message: str) -> None:
    if not ok:
        raise ValueError(message)


def execute(issue: PeripheralBus, image: bytes) -> None:
    for bank in range(7):
        issue(1, bank << 12, 0xFE120007 + bank)
    for bank in range(7):
        issue(0, bank << 12, 0, allow_unknown=True)
    for bank in range(7):
        require(
            issue(0, bank << 12, 0) == 0xFE120007 + bank, "memory precondition failed"
        )
    cpu = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
    for addr, size in (
        (0, 0x400000),
        (0x10000000, 8192),
        (0x20000000, 0x400000),
        (UART, 65536),
        (CONFIG, 4096),
        (BUS, 65536),
    ):
        cpu.mem_map(addr, size)
    cpu.mem_write(0, image)
    events = []
    uart = bytearray()
    mode = []

    def on_read(
        cpu: Uc, _access: int, addr: int, size: int, _value: int, _user: object
    ) -> None:
        if addr == UART + RIS:
            cpu.mem_write(addr, (5).to_bytes(4, "little"))
        if BUS <= addr < BUS + 65536:
            require(size == 4 and addr % 4 == 0, "invalid peripheral read")
            local = addr - BUS
            value = issue(0, local, 0)
            if value is None:
                raise ValueError("missing peripheral read data")
            cpu.mem_write(addr, value.to_bytes(4, "little"))
            events.append((0, local, value))

    def on_write(
        cpu: Uc, _access: int, addr: int, size: int, value: int, _user: object
    ) -> None:
        if addr == UART + 4:
            uart.append(value & 255)
            if uart.endswith(b"\n"):
                cpu.emu_stop()
        if addr == CONFIG:
            mode.append(value)
        if BUS <= addr < BUS + 65536:
            require(size == 4 and addr % 4 == 0, "invalid peripheral write")
            local = addr - BUS
            value &= 0xFFFFFFFF
            issue(1, local, value)
            events.append((1, local, value))

    cpu.hook_add(UC_HOOK_MEM_READ, on_read)
    cpu.hook_add(UC_HOOK_MEM_WRITE, on_write)
    cpu.emu_start(0x80, 0x3FFFFF, count=500000)
    expected = [
        (wr, bank * 0x1000 + 4 * i, 0x21787456 + bank + i)
        for bank in range(7)
        for wr in (1, 0)
        for i in range(32)
    ]
    require(
        events == expected and uart == b"Ok!\n" and mode == [1],
        "firmware result or bus transcript mismatch",
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--ivl-base",
        type=Path,
        default=os.environ.get("GREYHOUND_IVL_BASE"),
        help="Icarus compiler config directory",
    )
    p.add_argument("--netlist", type=Path, default=ROOT / "mapped/eFPGA.v")
    args = p.parse_args()
    work = ROOT / "workload"
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        bench = (work / "tb_icarus.sv").read_text()
        bench, count = re.subn(
            r"    initial begin\s*\$dumpfile.*?    end", "", bench, count=1, flags=re.S
        )
        require(count == 1, "unexpected upstream bench")
        for pin in (
            "clk_i",
            "rst_ni",
            "bitstream_data_i",
            "bitstream_valid_i",
            "fabric_io_west_in_i",
            "fabric_io_north_in_i",
        ):
            bench, count = re.subn(
                r"(?m)^    wire(\s*(?:\[[^\]]+\]\s*)?" + pin + r";)",
                r"    logic\1",
                bench,
            )
            require(count == 1, "missing board input " + pin)
        (d / "board.sv").write_text(
            bench.replace(
                "\nendmodule",
                "\n" + (work / "drive.svh").read_text() + "\nendmodule",
                1,
            )
        )
        shutil.copyfile(work / "words.hex", d / "words.hex")
        files = [
            ROOT / "technology/sg13g2_stdcell.v",
            work / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
            work / "RM_IHPSG13_1P_1024x16_c2_bm_bist.v",
            work / "fabric_config.sv",
            work / "fabric_wrapper.sv",
            args.netlist.resolve(),
            d / "board.sv",
        ]
        compiler = ["iverilog"] + (["-B", args.ivl_base] if args.ivl_base else [])
        subprocess.run(
            [*compiler, "-g2012", "-DFUNCTIONAL", "-s", "tb", "-o", d / "gate", *files],
            check=True,
        )
        with subprocess.Popen(
            ["vvp", d / "gate"],
            cwd=d,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as gate:

            def issue(
                wr: int, addr: int, data: int, allow_unknown: bool = False
            ) -> int | None:
                gate.stdin.write(f"{wr:x} {addr:x} {data:x}\n")
                gate.stdin.flush()
                line = gate.stdout.readline().strip()
                if wr:
                    require(line == "W", f"gate write failed at {addr:#x}: {line}")
                else:
                    require(
                        re.fullmatch(r"R [\da-fA-FxX]{8}", line),
                        f"invalid gate response {line!r}",
                    )
                    if allow_unknown and "x" in line.lower():
                        return None
                    return int(line[2:], 16)

            try:
                execute(
                    issue,
                    bytes.fromhex((work / "access_peripheral_sram.hex").read_text()),
                )
            finally:
                gate.stdin.close()
                gate.wait(timeout=60)
            require(gate.returncode == 0, "gate simulation did not complete")
        print(
            "Greyhound passed 224 firmware writes and 224 reads across seven banks. UART Ok!"
        )


if __name__ == "__main__":
    main()
