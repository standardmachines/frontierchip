"""Rebuild the three RISCBoy-180 ERAM graphics images and verify their pinned bytes."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPS = (
    "ppu_parallel_pixel_double",
    "ppu_parallel_pram_write",
    "ppu_parallel_scanbuf_width",
)
COMPILE_FLAGS = (
    "--target=riscv32-unknown-elf",
    "-march=rv32imb_zca_zcb_zbkb_zicsr_zilsd_zclsd",
    "-mabi=ilp32",
    "-std=gnu23",
    "-Os",
    "-ffreestanding",
    "-ffunction-sections",
    "-fdata-sections",
    "-Iinclude",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sprite_address(nm: str, elf: Path) -> int:
    symbols = subprocess.check_output([nm, "--defined-only", "-P", elf], text=True)
    matches = [
        row.split()[2] for row in symbols.splitlines() if row.startswith("sprite ")
    ]
    if len(matches) != 1:
        raise SystemExit(f"expected one sprite symbol in {elf.name}")
    address = int(matches[0], 16)
    if address % 4:
        raise SystemExit(f"PPU sprite in {elf.name} is not word-aligned: {address:#x}")
    return address


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--software", type=Path, default=HERE.parents[1] / "console/software"
    )
    parser.add_argument(
        "--output", type=Path, help="copy all verified images to this directory"
    )
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--lld", default="ld.lld")
    parser.add_argument("--objcopy", default="llvm-objcopy")
    parser.add_argument("--nm", default="llvm-nm")
    args = parser.parse_args()
    receipt = json.loads((HERE / "build-receipt.json").read_text())
    for name, expected in receipt["source_sha256"].items():
        if digest(args.software / name) != expected:
            raise SystemExit(f"source digest mismatch: {name}")
    with tempfile.TemporaryDirectory() as scratch:
        build = Path(scratch)

        def compile_object(source: str, out: Path) -> None:
            subprocess.run(
                [args.clang, *COMPILE_FLAGS, "-c", source, "-o", out],
                check=True,
                cwd=args.software,
            )

        startup = build / "crt0_eram.o"
        libc = build / "libc.o"
        compile_object("common/crt0_eram.S", startup)
        compile_object("common/libc.S", libc)
        for app in APPS:
            elf = build / f"{app}.elf"
            image = build / f"{app}.bin"
            raw = build / f"{app}.raw.o"
            aligned = build / f"{app}.o"
            compile_object(f"tests/eram/{app}.c", raw)
            # cproc_blit clears the low two address bits for every sprite, including byte arrays.
            subprocess.run(
                [
                    args.objcopy,
                    "--set-section-alignment=.rodata.sprite=4",
                    raw,
                    aligned,
                ],
                check=True,
            )
            subprocess.run(
                [
                    args.lld,
                    "--gc-sections",
                    "-T",
                    "ldscript/eram.ld",
                    aligned,
                    startup,
                    libc,
                    "-o",
                    elf,
                ],
                cwd=args.software,
                check=True,
            )
            actual_address = sprite_address(args.nm, elf)
            subprocess.run([args.objcopy, "-O", "binary", elf, image], check=True)
            expected = receipt["images"][image.name]
            actual = digest(image)
            if (
                image.stat().st_size != expected["bytes"]
                or actual != expected["sha256"]
                or actual_address != expected["sprite_address"]
            ):
                raise SystemExit(
                    f"rebuilt image mismatch: {image.name} sha256={actual} "
                    f"sprite={actual_address:#x}"
                )
            print(f"{actual}  {image.name}  sprite={actual_address:#x}")
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            for app in APPS:
                shutil.copyfile(build / f"{app}.bin", args.output / f"{app}.bin")


if __name__ == "__main__":
    main()
