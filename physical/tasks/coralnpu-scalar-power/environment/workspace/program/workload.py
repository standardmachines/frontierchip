"""Build scalar RV32F kernels and their independently rounded full-buffer oracle."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import struct
import subprocess
from pathlib import Path

PROGRAM_SHA = "6a1be3741040dc04bd3acb8fc9ef3793cfdc3c5b3e34fb310bd261094eb0ebf1"
DATA_BYTES = 800
LANES = 21
FETCH_LOOKAHEAD_BEATS = 4
NOP = (0x00000013).to_bytes(4, "little")


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def vectors(seed: int) -> tuple[bytes, bytes]:
    """Fill input and guard bytes, then compute both results using binary32 operations."""
    rng = random.Random(seed)
    initial = bytearray(rng.randbytes(DATA_BYTES))
    for offset in [
        *(12 * i for i in range(LANES)),
        *(256 + 4 * i for i in range(LANES)),
    ]:
        # Finite normal operands with varied mantissas and signs. The extra
        # binary64 precision evaluates each binary32 multiply exactly before rounding.
        bits = (
            (rng.randrange(2) << 31)
            | (rng.randrange(118, 136) << 23)
            | rng.getrandbits(23)
        )
        struct.pack_into("<I", initial, offset, bits)
    expected = initial.copy()
    total = 0.0
    for i in range(LANES):
        x = struct.unpack_from("<f", initial, 12 * i)[0]
        y = struct.unpack_from("<f", initial, 256 + 4 * i)[0]
        total = f32(total + f32(x * y))
        struct.pack_into("<f", expected, 512 + 8 * i, f32(x - y))
    struct.pack_into("<f", expected, 768, total)
    expected[773] = 0x57
    struct.pack_into("<H", expected, 778, 0x3B61)
    return bytes(initial), bytes(expected)


def write_lines(path: Path, raw: bytes) -> None:
    if not raw or len(raw) % 16:
        raise ValueError("AXI payload must contain full 128-bit beats")
    path.write_text(
        "".join(raw[i : i + 16][::-1].hex() + "\n" for i in range(0, len(raw), 16))
    )


def compile_firmware(out: Path, clang: str, linker: str, objcopy: str) -> bytes:
    source = Path(__file__).with_name("kernels.S")
    subprocess.run(
        [
            clang,
            "--target=riscv32-unknown-elf",
            "-march=rv32imf",
            "-mabi=ilp32f",
            "-c",
            source,
            "-o",
            out / "kernels.o",
        ],
        check=True,
    )
    command = [linker]
    if Path(linker).name == "rust-lld":
        command += ["-flavor", "gnu"]
    subprocess.run(
        [
            *command,
            "-m",
            "elf32lriscv",
            "-Ttext=0",
            "--image-base=0",
            "-e",
            "_start",
            "--no-relax",
            out / "kernels.o",
            "-o",
            out / "kernels.elf",
        ],
        check=True,
    )
    subprocess.run(
        [
            objcopy,
            "-O",
            "binary",
            "--only-section=.text",
            out / "kernels.elf",
            out / "kernels.bin",
        ],
        check=True,
    )
    return (out / "kernels.bin").read_bytes()


def build(
    out: Path,
    seed: int,
    clang: str,
    linker: str,
    objcopy: str,
    firmware: Path | None = None,
) -> int:
    """Prepare an AXI case from the source build or its authenticated packaged image."""
    out.mkdir(parents=True)
    code = (
        compile_firmware(out, clang, linker, objcopy)
        if firmware is None
        else firmware.read_bytes()
    )
    if hashlib.sha256(code).hexdigest() != PROGRAM_SHA:
        raise ValueError(
            "RV32F program differs from the verified assembly-source build"
        )
    # The instruction port can fetch beyond machine-pause before halt reaches the host.
    # Initialize the remainder of that beat and the following four 128-bit fetches.
    fill_bytes = -len(code) % 16 + 16 * FETCH_LOOKAHEAD_BEATS
    image = code + NOP * (fill_bytes // len(NOP))
    write_lines(out / "itcm.hex", image)
    initial, expected = vectors(seed)
    write_lines(out / "initial.hex", initial)
    write_lines(out / "expected.hex", expected)
    metadata = {
        "seed": seed,
        "units": LANES * 2,
        "itcm_beats": len(image) // 16,
        "dtcm_beats": len(initial) // 16,
        "sha256": {
            name: hashlib.sha256((out / name).read_bytes()).hexdigest()
            for name in ("itcm.hex", "initial.hex", "expected.hex")
        },
    }
    metadata["sha256"]["kernels.bin"] = hashlib.sha256(code).hexdigest()
    (out / "workload.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata["itcm_beats"]


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--seed", type=int, default=17)
    cli.add_argument("--clang", default="clang")
    cli.add_argument("--linker", default="ld.lld")
    cli.add_argument("--objcopy", default="llvm-objcopy")
    args = cli.parse_args()
    build(args.out, args.seed, args.clang, args.linker, args.objcopy)


if __name__ == "__main__":
    main()
