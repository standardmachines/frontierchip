"""Command-driver judge workload for greyhound-efpga (eFPGA)."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BUS = 0x50000000
UART = 0x30000000
CONFIG = 0x40000000
RIS = 65288


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _simulator(directory: Path) -> tuple[Path, Path, Path]:
    suite = Path("/opt/oss-cad-suite/bin")
    compiler = suite / "iverilog" if (suite / "iverilog").is_file() else shutil.which("iverilog")
    if compiler is None:
        raise FileNotFoundError("Icarus Verilog is required")
    compiler = Path(compiler).resolve(strict=True)
    runtime = compiler.with_name("vvp").resolve(strict=True)
    base = (compiler.parent.parent / "lib/ivl").resolve(strict=True)
    config = (base / "vvp.conf").read_text().splitlines(keepends=True)
    if not any(line.strip() == "flag:DLL=vvp.tgt" for line in config):
        raise RuntimeError("invalid Icarus vvp target")
    profile = directory / "ivl"
    profile.mkdir()
    for source in base.iterdir():
        target = profile / source.name
        if source.name in {"ivl", "ivlpp"}:
            target.write_text(f'#!/bin/sh\nexec {shlex.quote(str(source))} "$@"\n')
            target.chmod(0o700)
        elif source.name != "vvp.conf":
            target.symlink_to(source)
    (profile / "vvp.conf").write_text(
        "".join(line for line in config if line.strip() != "functor:nodangle")
    )
    return compiler, runtime, profile


def _drive_block(period_ps: int, trace_path: Path) -> str:
    half_lo = period_ps // 2
    half_hi = period_ps - half_lo
    settle_lo = max(1, half_lo // 2)
    settle_hi = max(1, half_hi // 2)
    return f"""
logic [31:0] words [0:3745];
integer wr, addr, data, n;
logic observed_busy;

always begin
    #{half_lo} clk_i = 1'b1;
    #{half_hi} clk_i = 1'b0;
end

initial begin
    clk_i = 1'b0; rst_ni = 1'b0; bitstream_data_i = 32'b0; bitstream_valid_i = 1'b0;
    observed_busy = 1'b0;
    fabric_io_north_in_i = '0; fabric_io_west_in_i = '0;
    fabric_rs1_i = 32'b0; fabric_rs2_i = 32'b0; fabric_xif_or_periph_i = 1'b1;
    fabric_req_i = 1'b0; fabric_we_i = 1'b0; fabric_be_i = 4'b0;
    fabric_addr_i = 24'b0; fabric_wdata_i = 32'b0;
    $dumpfile({json.dumps(str(trace_path))});
    $dumpvars(0, tb.fabric_wrapper.eFPGA);
    $readmemh("words.hex", words);
    repeat (4) @(negedge clk_i);
    rst_ni = 1'b1;
    for (integer i = 0; i < 3746; i = i + 1) begin
        bitstream_data_i = words[i];
        bitstream_valid_i = 1'b1;
        @(posedge clk_i);
        #(1);
        if (busy_o === 1'b1) observed_busy = 1'b1;
        @(negedge clk_i);
    end
    bitstream_valid_i = 1'b0;
    repeat (10) @(negedge clk_i);
    if (!(observed_busy && configured_o === 1'b1 && busy_o === 1'b0))
        $fatal(1, "configuration failed");
    forever begin
        n = $fscanf(32'h80000000, "%h %h %h", wr, addr, data);
        if ($feof(32'h80000000)) begin
            $display("FC_DURATION_PS=%0d", $time);
            $finish;
        end
        if (n != 3) $fatal(1, "bad firmware bus request");
        fabric_req_i = 1'b1; fabric_we_i = wr[0]; fabric_be_i = 4'hf;
        fabric_addr_i = addr[23:0]; fabric_wdata_i = data;
        #({settle_lo});
        if (fabric_gnt_o !== 1'b1) $fatal(1, "request not granted");
        @(posedge clk_i);
        #({settle_hi});
        if (fabric_rvalid_o !== 1'b1) $fatal(1, "response missing");
        if (wr) $display("W"); else $display("R %08h", fabric_rdata_o);
        $fflush();
        @(negedge clk_i);
        fabric_req_i = 1'b0;
    end
end
"""


def _execute(cpu_cls, issue, image: bytes) -> None:
    for bank in range(7):
        issue(1, bank << 12, 0xFE120007 + bank)
    for bank in range(7):
        issue(0, bank << 12, 0, allow_unknown=True)
    for bank in range(7):
        if issue(0, bank << 12, 0) != 0xFE120007 + bank:
            raise ValueError("memory precondition failed")
    memory = {
        base: bytearray(size)
        for base, size in (
            (0, 0x400000),
            (0x10000000, 8192),
            (0x20000000, 0x400000),
            (UART, 65536),
            (CONFIG, 4096),
            (BUS, 65536),
        )
    }
    memory[0][: len(image)] = image
    events = []
    uart = bytearray()
    mode = []

    def location(addr: int, size: int) -> tuple[bytearray, int]:
        base = addr & 0xF0000000
        region = memory.get(base)
        offset = addr - base
        if region is None or not 0 <= offset <= len(region) - size:
            raise ValueError(f"firmware address outside board map: {addr:#x}")
        return region, offset

    def read(addr: int, size: int) -> int:
        if addr == UART + RIS:
            return 5
        region, offset = location(addr, size)
        if BUS <= addr < BUS + 65536:
            if size != 4 or addr % 4 != 0:
                raise ValueError("invalid peripheral read")
            val = issue(0, offset, 0)
            if val is None:
                raise ValueError("missing peripheral read data")
            events.append((0, offset, val))
            return val
        return int.from_bytes(region[offset : offset + size], "little")

    def write(addr: int, size: int, value: int) -> None:
        region, offset = location(addr, size)
        region[offset : offset + size] = value.to_bytes(size, "little")
        if addr == UART + 4:
            uart.append(value & 255)
        if addr == CONFIG:
            mode.append(value)
        if BUS <= addr < BUS + 65536:
            if size != 4 or addr % 4 != 0:
                raise ValueError("invalid peripheral write")
            issue(1, offset, value)
            events.append((1, offset, value))

    cpu = cpu_cls(read, write)
    for _ in range(500_000):
        cpu.step()
        if uart.endswith(b"\n"):
            break
    else:
        raise ValueError("firmware did not finish its UART line")
    expected = [
        (wr, bank * 0x1000 + 4 * i, 0x21787456 + bank + i)
        for bank in range(7)
        for wr in (1, 0)
        for i in range(32)
    ]
    if events != expected or uart != b"Ok!\n" or mode != [1]:
        raise ValueError(f"firmware result or bus transcript mismatch: UART={bytes(uart)!r}")


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    period_ps = int(os.environ["FC_PERIOD_PS"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    spec = importlib.util.spec_from_file_location("rv32", kit_root / "workload/rv32.py")
    assert spec and spec.loader
    rv32 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rv32)

    work_assets = kit_root / "workload"
    with tempfile.TemporaryDirectory(prefix="fc-greyhound-") as tmp:
        d = Path(tmp)
        bench = (work_assets / "tb_icarus.sv").read_text()
        bench = bench.replace("`timescale 1ns/1ps", "`timescale 1ps/1ps")
        bench, count = re.subn(
            r"    initial begin\s*\$dumpfile.*?    end", "", bench, count=1, flags=re.S
        )
        if count != 1:
            raise RuntimeError("unexpected tb_icarus.sv dump block")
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
            if count != 1:
                raise RuntimeError("missing board input " + pin)
        # Keep break_comb_loop delay at 100ps (0.1ns) under 1ps timescale.
        bench = bench.replace("assign #0.1 X = A;", "assign #100 X = A;")
        (d / "board.sv").write_text(
            bench.replace("\nendmodule", "\n" + _drive_block(period_ps, trace_path) + "\nendmodule", 1)
        )
        shutil.copyfile(work_assets / "words.hex", d / "words.hex")
        files = [
            kit_root / "technology/sg13g2_stdcell.v",
            work_assets / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
            work_assets / "RM_IHPSG13_1P_1024x16_c2_bm_bist.v",
            work_assets / "fabric_config.sv",
            work_assets / "fabric_wrapper.sv",
            netlist.resolve(),
            d / "board.sv",
        ]
        compiler, runtime, profile = _simulator(d)
        subprocess.run(
            [compiler, "-B", profile, "-g2012", "-DFUNCTIONAL", "-s", "tb", "-o", d / "gate", *files],
            check=True,
        )
        image = bytes.fromhex((work_assets / "access_peripheral_sram.hex").read_text())
        duration_ps = None
        try:
            with subprocess.Popen(
                [runtime, d / "gate"],
                cwd=d,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            ) as gate:
                assert gate.stdin and gate.stdout

                def issue(wr: int, addr: int, data: int, allow_unknown: bool = False) -> int | None:
                    gate.stdin.write(f"{wr:x} {addr:x} {data:x}\n")
                    gate.stdin.flush()
                    while True:
                        line = gate.stdout.readline()
                        if not line:
                            raise ValueError("gate simulator closed unexpectedly")
                        s = line.strip()
                        if s.startswith("VCD info:"):
                            continue
                        if wr:
                            if s != "W":
                                raise ValueError(f"gate write failed at {addr:#x}: {s!r}")
                            return None
                        if not re.fullmatch(r"R [\da-fA-FxX]{8}", s):
                            raise ValueError(f"invalid gate response {s!r}")
                        if allow_unknown and "x" in s.lower():
                            return None
                        return int(s[2:], 16)

                try:
                    _execute(rv32.Cpu, issue, image)
                finally:
                    gate.stdin.close()
                rest = gate.stdout.read()
                gate.wait(timeout=120)
                if gate.returncode != 0:
                    raise ValueError(f"gate simulation exited {gate.returncode}: {rest[-500:]}")
                m = re.search(r"^FC_DURATION_PS=(\d+)$", rest, re.M)
                if not m:
                    raise RuntimeError(f"missing FC_DURATION_PS from greyhound simulation: {rest[-500:]}")
                duration_ps = int(m.group(1))
        except ValueError as exc:
            _write_completion(
                completion_path,
                {"status": "fail", "reason": str(exc)},
            )
            return 1

    msg = "Greyhound passed 224 firmware writes and 224 reads across seven banks. UART Ok!"
    _write_completion(
        completion_path,
        {
            "status": "pass",
            "units": 448,
            "writes": 224,
            "reads": 224,
            "duration_ps": duration_ps,
            "stdout": msg,
        },
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
