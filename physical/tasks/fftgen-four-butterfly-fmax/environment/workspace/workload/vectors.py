"""Make physical-address binary32 inputs and an independent DFT for the 1024-point FFT."""

import argparse
import cmath
import math
import random
import struct
from pathlib import Path

LENGTH = 1024
PUBLIC_SEED = 0x4D463330


def seeded_samples(seed: int) -> tuple[tuple[int, complex], ...]:
    """Draw independent signed real and imaginary components in time order."""
    rng = random.Random(seed)
    return tuple(
        (index, complex(rng.random() - 0.5, rng.random() - 0.5))
        for index in range(LENGTH)
    )


CASES = (
    ((0, 0.75 + 0.5j),),
    ((0, 0.75 + 0.25j), (17, -0.5j), (209, 0.25 - 0.125j), (736, -0.5 + 0.25j)),
    tuple((i, 0.25 * cmath.exp(2j * math.pi * 37 * i / LENGTH)) for i in range(LENGTH)),
    seeded_samples(PUBLIC_SEED),
)


def bank_address(index: int) -> int:
    """Apply the published round7 swizzle to a ten-bit FFT index."""
    return (((index ^ (index >> 4) ^ (index >> 8)) & 15) << 6) | (index >> 4)


def float_bits(number: float) -> int:
    return struct.unpack(">I", struct.pack(">f", number))[0]


def vectors(samples: tuple[tuple[int, complex], ...], out: Path) -> None:
    """Write all 1024 physical addresses and expected real/imaginary limits for each output bin."""
    if len({index for index, _ in samples}) != len(samples) or any(
        index not in range(LENGTH) for index, _ in samples
    ):
        raise ValueError("indices must be distinct and within the transform")
    inputs = [0] * LENGTH
    outputs = [""] * LENGTH
    quantized = []
    for index, value in samples:
        bit_reversed = int(f"{index:010b}"[::-1], 2)
        word = struct.pack(">ff", value.real, value.imag)
        inputs[bank_address(bit_reversed)] = int.from_bytes(word, "big")
        quantized.append((index, complex(*struct.unpack(">ff", word))))
    # The FPU truncates intermediate products. Bound accumulated absolute error
    # relative to the input norm, including bins whose signed terms cancel.
    tolerance = 3e-5 * sum(abs(value) for _, value in quantized)
    for k in range(LENGTH):
        spectrum = sum(
            value * cmath.exp(-2j * math.pi * index * k / LENGTH)
            for index, value in quantized
        )
        outputs[bank_address(k)] = "".join(
            f"{float_bits(edge):08x}"
            for component in (spectrum.real, spectrum.imag)
            for edge in (component - tolerance, component + tolerance)
        )
    out.mkdir(exist_ok=True, parents=True)
    (out / "input.hex").write_text("".join(f"{word:016x}\n" for word in inputs))
    (out / "bounds.hex").write_text("\n".join(outputs) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=int, choices=range(len(CASES)))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    vectors(CASES[args.case], args.output)
