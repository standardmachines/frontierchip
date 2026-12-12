"""Program an eight-input, eight-output INT8 NVDLA layer over the upstream CSB/AXI trace ABI."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from public_inputs import project

REVISION = "1a65f1f5b48268accaa47c95f95c2601918be095"
CASE = "dc_1x1x8_1x1x8x1_int8_0"
FEATURE, WEIGHT, OUTPUT = 0x80000400, 0x90000000, 0xA0000000
FEATURES = [3, -2, 1, 4, -3, 2, -1, 1]
WEIGHTS = [
    [1, 2, 3, 4, 5, 6, 7, 8],
    [-1, -2, -3, -4, -5, -6, -7, -8],
    [1, 0, 0, 0, 0, 0, 0, 0],
    [0, 1, 0, 0, 0, 0, 0, 0],
    [127, -128, 127, 127, -128, 127, -128, 127],
    [-128, 127, -128, -128, 127, -128, 127, -128],
    [4, 3, -2, 2, 1, 0, 5, -4],
    [0, 0, 0, 0, 0, 0, 0, 0],
]


def tensor(features: list[int], kernels: list[list[int]], scale: int = 1) -> bytes:
    if len(features) != 8 or len(kernels) != 8 or any(len(row) != 8 for row in kernels):
        raise ValueError("the programmed layer requires 8 input and 8 output channels")
    if any(
        type(v) is not int or not -128 <= v <= 127
        for v in [*features, *(w for row in kernels for w in row)]
    ):
        raise ValueError("features and uncompressed weights must be signed INT8")
    if type(scale) is not int or not 1 <= scale <= 32767:
        raise ValueError("expected a positive signed SDP conversion scale")
    accumulators = [
        sum(x * w for x, w in zip(features, row, strict=True)) for row in kernels
    ]
    return bytes(max(-128, min(127, acc * scale)) & 255 for acc in accumulators)


def register_map(
    source: Path,
    units: tuple[str, ...] = ("GLB", "SDP", "CDMA", "CSC", "CMAC_A", "CMAC_B", "CACC"),
) -> dict[str, int]:
    registers = {}
    for unit in units:
        name = "NVDLA_" + unit
        rdl = project(source, "spec/manual/" + name + ".rdl")
        (base,) = re.findall(
            r"regs_" + name + r"\s+" + name + r"\s+@(0x[\da-fA-F]+);", rdl
        )
        for reg, offset in re.findall(r"\}\s*(\w+)\s+@(0x[\da-fA-F]+);", rdl):
            address = int(base, 16) + int(offset, 16)
            if address % 4:
                raise ValueError(f"unaligned CSB register {name}.{reg}")
            registers[name + "." + reg + "_0"] = address // 4
    return registers


def make_trace(
    source: Path, features: list[int], kernels: list[list[int]], scale: int = 1
) -> tuple[bytes, bytes]:
    expected = tensor(features, kernels, scale)
    regs = register_map(source)
    writes = {
        "NVDLA_CDMA.D_WEIGHT_SIZE_1_0": 7,
        "NVDLA_CSC.D_WEIGHT_SIZE_EXT_1_0": (7 << 16) | 7,
        "NVDLA_CSC.D_DATAOUT_SIZE_1_0": 7,
        "NVDLA_CACC.D_DATAOUT_SIZE_1_0": 7,
        "NVDLA_SDP.D_DATA_CUBE_CHANNEL_0": 7,
        "NVDLA_CDMA.D_CVT_CFG_0": 0,
        "NVDLA_CACC.D_CLIP_CFG_0": 0,
        "NVDLA_SDP.D_DP_BS_CFG_0": 1,
        "NVDLA_SDP.D_DP_BN_CFG_0": 1,
        "NVDLA_SDP.D_DP_EW_CFG_0": 1,
        "NVDLA_SDP.D_CVT_OFFSET_0": 0,
        "NVDLA_SDP.D_CVT_SCALE_0": scale,
        "NVDLA_SDP.D_CVT_SHIFT_0": 0,
    }
    inputs = [
        (FEATURE, bytes(x & 255 for x in features)),
        (WEIGHT, bytes(w & 255 for row in kernels for w in row) + bytes(64)),
    ]
    return control_trace(source, CASE, regs, writes, inputs, expected, 1), expected


def control_trace(
    source: Path,
    case: str,
    regs: dict[str, int],
    writes: dict[str, int],
    inputs: list[tuple[int, bytes]],
    expected: bytes,
    interrupt: int,
) -> bytes:
    lines = project(
        source, f"verif/tests/trace_tests/nv_small/{case}/{case}.cfg"
    ).splitlines()
    trace = bytearray()

    def emit(op: int, *words: int) -> None:
        trace.extend(struct.pack("<B" + "I" * len(words), op, *words))

    for addr, payload in [*inputs, (OUTPUT, bytes(v ^ 255 for v in expected))]:
        emit(5, addr, len(payload))
        trace.extend(payload)
    seen = set()
    for line in lines:
        control = re.fullmatch(
            r"(reg_write|poll_reg_equal)\(([\w.]+),\s*(0x[\da-fA-F]+)\);", line
        )
        if control:
            operation, reg, value = control.groups()
            if operation == "reg_write":
                emit(2, regs[reg], writes.get(reg, int(value, 16)))
                seen.add(reg)
            else:
                emit(3, regs[reg], 0xFFFFFFFF, int(value, 16))
    if not writes.keys() <= seen:
        raise ValueError("upstream layer omits a required configuration register")
    emit(1)  # Wait for completion interrupt.
    emit(
        3, regs["NVDLA_GLB.S_INTR_STATUS_0"], interrupt, interrupt
    )  # Verify the completing engine's group-zero interrupt status.
    name = b"tensor.bin"
    emit(4, OUTPUT, len(expected))
    trace.extend(expected + struct.pack("<I", len(name)) + name)
    emit(255)
    return bytes(trace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    trace, result = make_trace(args.source, FEATURES, WEIGHTS)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "trace.bin").write_bytes(trace)
    (args.output / "expected.bin").write_bytes(result)
    print(
        json.dumps(
            {
                "upstream": REVISION,
                "multiply_accumulates": 64,
                "tensor_hex": result.hex(),
                "trace_sha256": hashlib.sha256(trace).hexdigest(),
            }
        )
    )
