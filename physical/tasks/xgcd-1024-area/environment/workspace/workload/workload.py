"""Verify arithmetic results sampled from the tapeout's 2,049-bit JTAG data register."""

import argparse
from math import gcd
from pathlib import Path

BITS = 1024
MASK = (1 << BITS) - 1


def signed(word: int) -> int:
    return word - (1 << BITS) if word >> (BITS - 1) else word


def verify(a: int, b: int, word: int) -> None:
    if not (0 < a <= MASK and 0 < b <= MASK and (a | b) & 1):
        raise ValueError(
            "operands must be positive 1024-bit integers with at least one odd input"
        )
    if word >> (2 * BITS) != 1:
        raise ValueError("expected a complete 2,049-bit done response")
    ca, cb = signed(word & MASK), signed((word >> BITS) & MASK)
    if a * ca + b * cb != gcd(a, b):
        raise ValueError("incorrect Bézout identity")


def vectors() -> list[tuple[int, int]]:
    # Leave headroom for signed coefficient encodings and exercise long carry chains.
    x, y = 1, 1
    while y.bit_length() < 1018:
        x, y = y, x + y
    return [
        (13, 21),
        (21, 13),
        (x, y),
        ((1 << 1016) + 1, (1 << 1012) - 1),
        (9 * ((1 << 1013) + 1), 9 * ((1 << 1009) - 1)),
        ((1 << 1017) - 50, (1 << 1010) + 7),
    ]


def check(path: Path) -> None:
    lines = path.read_text().splitlines()
    if len(lines) != len(vectors()):
        raise ValueError("incomplete or repeated trial")
    for index, ((a, b), line) in enumerate(zip(vectors(), lines, strict=True)):
        fields = line.split()
        if len(fields) != 2 or int(fields[0]) != index:
            raise ValueError("missing or reordered observation")
        verify(a, b, int(fields[1], 16))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("inputs")
    sub.add_parser("check").add_argument("trace", type=Path)
    o = p.parse_args()
    if o.cmd == "inputs":
        for a, b in vectors():
            print(f"{a:0256x} {b:0256x}")
    else:
        check(o.trace)
