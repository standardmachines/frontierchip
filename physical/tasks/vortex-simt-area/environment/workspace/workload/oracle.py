"""Generate input memory and independently check a four-warp Vortex execution."""

from __future__ import annotations

import argparse
import random
import struct
from pathlib import Path

THREADS = 16
TEXT, INPUT, OUTPUT = 0x10000, 0x18000, 0xE000
MEMORY_SIZE = 0x20000
MASK = (1 << 32) - 1
SUCCESS = (
    "Vortex PASS: 16 vector sums, 16 divergent gathers, 16 shared-memory reductions "
    "and 16 hardware lane identities."
)


def stimulus(program: bytes, seed: int) -> bytes:
    if not program or len(program) % 4 or len(program) > INPUT - TEXT:
        raise ValueError("RV32 instructions must fit the aligned program window")
    rng = random.Random(seed)
    memory = bytearray([0xA5]) * MEMORY_SIZE
    memory[TEXT : TEXT + len(program)] = program
    words = [rng.getrandbits(32) for _ in range(2 * THREADS)]
    struct.pack_into("<32I", memory, INPUT, *words)
    return bytes(memory)


def expected_image(before: bytes) -> bytes:
    """Compute the complete memory contents after one four-warp launch."""
    if len(before) != MEMORY_SIZE:
        raise ValueError("wrong memory size")
    a = struct.unpack_from("<16I", before, INPUT)
    b = struct.unpack_from("<16I", before, INPUT + 64)
    sums = [(x + y) & MASK for x, y in zip(a, b, strict=True)]
    gathers = [
        (value ^ b[(3 * i + 1) % THREADS])
        if i % 2
        else (value + a[THREADS - 1 - i]) & MASK
        for i, value in enumerate(sums)
    ]
    total = sum(gathers) & MASK
    identities = [
        (4 << 20) | (4 << 16) | (1 << 12) | ((i // 4) << 4) | (i % 4)
        for i in range(THREADS)
    ]
    reference = bytearray(before)
    for group, words in enumerate((sums, gathers, [total] * THREADS, identities)):
        struct.pack_into("<16I", reference, OUTPUT + 64 * group, *words)
    return bytes(reference)


def check(before: bytes, after: bytes) -> None:
    if len(after) != MEMORY_SIZE:
        raise ValueError("wrong memory size")
    reference = expected_image(before)
    if after != reference:
        bad = next(
            i for i, (x, y) in enumerate(zip(after, reference, strict=True)) if x != y
        )
        raise ValueError(
            f"memory mismatch at 0x{bad:x}: saw {after[bad]:02x}, expected {reference[bad]:02x}"
        )


def render_image(before: bytes, template: Path) -> str:
    """Embed an external memory image and its independent CPU output in an HDL bench."""
    after = expected_image(before)
    text = template.read_text()
    for token, array, image, addresses in (
        (
            "@MEMORY@",
            "memory",
            before,
            (i for i, v in enumerate(before) if v != 0xA5),
        ),
        ("@EXPECTED@", "answer", after, range(OUTPUT, OUTPUT + 256)),
    ):
        if text.count(token) != 1:
            raise ValueError(f"invalid bench marker {token}")
        text = text.replace(
            token,
            "\n".join(f"        {array}[{i}]=8'h{image[i]:02x};" for i in addresses),
        )
    return text


def render(program: bytes, seed: int, template: Path) -> str:
    return render_image(stimulus(program, seed), template)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate")
    generate.add_argument("program", type=Path)
    generate.add_argument("input", type=Path)
    generate.add_argument("--seed", required=True, type=int)
    bench = commands.add_parser("bench")
    bench.add_argument("program", type=Path)
    bench.add_argument("output", type=Path)
    bench.add_argument("--seed", required=True, type=int)
    verify = commands.add_parser("check")
    verify.add_argument("input", type=Path)
    verify.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "generate":
        args.input.write_bytes(stimulus(args.program.read_bytes(), args.seed))
    elif args.command == "bench":
        template = Path(__file__).with_name("bench.sv.in")
        args.output.write_text(render(args.program.read_bytes(), args.seed, template))
    else:
        check(args.input.read_bytes(), args.output.read_bytes())
        print(SUCCESS)


if __name__ == "__main__":
    main()
