"""Build and authenticate participant RISC-V assembly at its architectural load address."""

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path


def build_image(source: Path, isa: str, address: str, expected: str) -> bytes:
    """Assemble and link a freestanding .text image at a frozen address."""
    width = isa[2:4]
    if not isa.startswith("rv") or width not in {"32", "64"}:
        raise ValueError(f"unsupported RISC-V ISA {isa}")
    clang = os.environ.get("RISCV_CLANG", "clang")
    linker = os.environ.get("RISCV_LD", "ld.lld")
    objcopy = os.environ.get("RISCV_OBJCOPY", "llvm-objcopy")
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        subprocess.run(
            [
                clang,
                f"--target=riscv{width}-none-elf",
                "-march=" + isa,
                "-mabi=" + ("ilp32" if width == "32" else "lp64"),
                "-mno-relax",
                "-c",
                source.resolve(),
                "-o",
                "program.o",
            ],
            cwd=stage,
            check=True,
        )
        subprocess.run(
            [
                linker,
                "-flavor",
                "gnu",
                "-m",
                "elf" + width + "lriscv",
                "--no-relax",
                "--no-undefined",
                "--image-base=0",
                "-e",
                "_start",
                "-Ttext=" + address,
                "program.o",
                "-o",
                "program.elf",
            ],
            cwd=stage,
            check=True,
        )
        subprocess.run(
            [
                objcopy,
                "-O",
                "binary",
                "--only-section=.text",
                "program.elf",
                "program.bin",
            ],
            cwd=stage,
            check=True,
        )
        data = (stage / "program.bin").read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("compiled RISC-V image differs from the published digest")
    return data


def assemble(workload: Path, output: Path) -> None:
    spec = json.loads((workload / "core.json").read_text())
    binary = build_image(
        workload / "boot.S", spec["isa"], spec["load_address"], spec["boot_sha256"]
    )
    output.write_bytes(binary)
