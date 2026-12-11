"""Build the public RV32 tile program and independently compute its expected 64-word checksum."""
# SPDX-License-Identifier: Apache-2.0

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def checksum() -> int:
    coords = range(8)
    left = [[3 * row - 2 * col + 1 for col in coords] for row in coords]
    right = [[2 * row + col - 5 + (row ^ col) for col in coords] for row in coords]
    result = 0x811C9DC5
    for row in left:
        for col in zip(*right, strict=True):
            dot = sum(x * y for x, y in zip(row, col, strict=True))
            result = (result ^ dot) * 0x01000193 & 0xFFFFFFFF
    return result


def compile_program(out: Path, clang: str, linker: str, objcopy: str) -> None:
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    signature = f"{checksum():08x}"
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        work = Path(scratch)
        common = [
            clang,
            "-target",
            "riscv32-unknown-elf",
            "-march=rv32ima_zicsr",
            "-mabi=ilp32",
            "-O2",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-stack-protector",
            "-fno-pic",
            "-msmall-data-limit=0",
            "-mno-relax",
            "-c",
        ]
        for name in ("boot.S", "tile.c"):
            subprocess.run(
                [
                    *common,
                    f"-DEXPECTED_CHECKSUM=0x{signature}u",
                    HERE / name,
                    "-o",
                    work / (name + ".o"),
                ],
                check=True,
            )
        elf = work / "tile.elf"
        subprocess.run(
            [
                linker,
                "-m",
                "elf32lriscv",
                "--no-relax",
                "-T",
                HERE / "tile.ld",
                work / "boot.S.o",
                work / "tile.c.o",
                "-o",
                elf,
            ],
            check=True,
        )
        result = work / "result"
        result.mkdir()
        subprocess.run(
            [objcopy, "-O", "binary", elf, result / "tile-matmul.bin"], check=True
        )
        (result / "expected.json").write_text(
            json.dumps(
                {
                    "stdout": signature + "\n",
                    "exit_code": 0,
                    "halted": True,
                    "units": 1,
                    "unit": "one four-core 8 by 8 matrix product",
                },
                indent=2,
            )
            + "\n"
        )
        result.rename(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--clang", default="clang")
    p.add_argument("--linker", default="ld.lld")
    p.add_argument("--objcopy", default="llvm-objcopy")
    args = p.parse_args()
    compile_program(args.out, args.clang, args.linker, args.objcopy)
