"""Derive deterministic Wishbone transactions from a fixed-point training example."""

import argparse
from pathlib import Path

# Each Wishbone unit is 2^-12; neural state uses 24 fractional bits.
ONE = 1 << 12
HALF = ONE // 2
WEIGHTS = [
    [[ONE, 0], [0, ONE]],
    [[ONE, 0], [0, ONE]],
    [[HALF, HALF], [ONE // 4, ONE // 4]],
]


def operations() -> list[tuple[str, int, int]]:
    """Check all weights, both outputs and the tie-breaking class through public ports."""
    ops = []

    def wr(address: int, value: int) -> None:
        ops.append(("W", address, value))

    def rd(address: int, expected: int) -> None:
        ops.append(("R", address, expected))

    def propagate(which: int) -> None:
        address = 0x700000 + which
        wr(address, 0)
        rd(address, 0)
        wr(address, 1)
        ops.append(("C", 0, 12))  # three forward/backward synapse-neuron stages
        rd(address, 0xFFFFFFFF)

    def check_outputs(values: tuple[int, int]) -> None:
        for i, value in enumerate(values):
            rd(0x500000 + i, value)
        rd(0x700002, ONE * (values[1] >= values[0]))

    def weight_address(layer: int, i: int, j: int) -> int:
        return (layer << 20) | (i << 10) | j

    for layer, weights in enumerate(WEIGHTS):
        for i, row in enumerate(weights):
            for j, weight in enumerate(row):
                address = weight_address(layer, i, j)
                wr(address, weight)
                rd(address, weight)
    for i, v in enumerate((ONE, 0)):
        wr(0x400000 + i, v)
        rd(0x400000 + i, v)
        wr(0x600000 + i, v)
    rd(0x700003, 0)
    propagate(0)
    check_outputs((HALF, HALF))

    # With logits tied, the output error is +/-1/2 times the derivative 1/4.
    # Old equal output weights cancel these errors at the hidden layers.
    propagate(1)
    delta = ONE // (2 * 4 * 128)
    assert delta == 4
    for layer, weights in enumerate(WEIGHTS):
        for i, row in enumerate(weights):
            for j, weight in enumerate(row):
                updated = weight
                if layer == 2 and i == 0:
                    updated += delta if j == 0 else -delta
                rd(weight_address(layer, i, j), updated)
    propagate(0)
    # The two unequal logits yield 2^0 and 2^-1; for their sum of 3/2 the
    # hardware reciprocal segment is 157/128 - (3/8)*(3/2) = 85/128.
    reciprocal = ONE * 85 // 128
    check_outputs((reciprocal, reciprocal // 2))
    for i, v in enumerate((0, ONE)):
        wr(0x400000 + i, v)
    propagate(0)
    check_outputs((HALF, HALF))
    return ops


def render() -> str:
    return "".join(
        f"{mode} {addr:06x} {data:08x}\n" for mode, addr, data in operations()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    if args.check:
        if args.output.read_text() != expected:
            raise SystemExit("Wishbone reference transactions differ")
    else:
        args.output.write_text(expected)
