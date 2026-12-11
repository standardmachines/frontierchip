"""Generate three contiguous frames and bit-exact radix-two DIF reference spectra."""

import argparse
import math
import random
from itertools import pairwise
from pathlib import Path

N = 2048
WIDTHS = (15, 16, 17, 17, 18, 18, 19, 19, 20, 20, 21, 21)
COEFFICIENT_WIDTHS = (19, 20, 21, 21, 22, 22, 23, 23, 24)
Sample = tuple[int, int]


def signed(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return ((value + sign) % (2 * sign)) - sign


def narrow(value: int, drop: int, bits: int) -> int:
    """Round the discarded fraction to nearest even, then wrap to the physical word."""
    quotient, residue = divmod(value, 1 << drop)
    half_test = 2 * residue - (1 << drop)
    return signed(quotient + (half_test > 0 or (half_test == 0 and quotient % 2)), bits)


def coefficient(span: int, lane: int, bits: int) -> Sample:
    angle = -math.tau * lane / span
    scale = 1 << (bits - 2)
    return (round(scale * math.cos(angle)), round(scale * math.sin(angle)))


def transform(frame: list[Sample]) -> list[Sample]:
    if len(frame) != N:
        raise ValueError("fftmain consumes exactly 2048 complex samples")
    values = list(frame)
    for stage, (iw, ow) in enumerate(pairwise(WIDTHS)):
        span = N >> stage
        half = span // 2
        drop = iw + 1 - ow
        cbits = COEFFICIENT_WIDTHS[stage] if stage < len(COEFFICIENT_WIDTHS) else 2
        weights = [coefficient(span, lane, cbits) for lane in range(half)]
        for base in range(0, N, span):
            for lane, (wr, wi) in enumerate(weights):
                left = base + lane
                right = left + half
                ar, ai = values[left]
                br, bi = values[right]
                dr, di = ar - br, ai - bi
                values[left] = narrow(ar + br, drop, ow), narrow(ai + bi, drop, ow)
                values[right] = (
                    narrow(wr * dr - wi * di, drop + cbits - 2, ow),
                    narrow(wi * dr + wr * di, drop + cbits - 2, ow),
                )
    # The last physical stage writes and reads a bit-reversal buffer.
    return [values[int(f"{k:011b}"[::-1], 2)] for k in range(N)]


def pack(sample: Sample, width: int) -> int:
    mask = (1 << width) - 1
    return ((sample[0] & mask) << width) | (sample[1] & mask)


def frames(seed: int) -> list[list[Sample]]:
    rng = random.Random(seed)
    impulse = [(0, 0)] * N
    impulse[rng.randrange(N)] = (12288, -8192)
    tones = [(rng.choice((3, 17, 93)), 5800), (rng.choice((11, 59, 127)), -7000)]
    tone = []
    for n in range(N):
        tone.append(
            (
                round(sum(a * math.cos(math.tau * k * n / N) for k, a in tones)),
                round(sum(a * math.sin(math.tau * k * n / N) for k, a in tones)),
            )
        )
    full = [
        (rng.randrange(-16384, 16384), rng.randrange(-16384, 16384)) for _ in range(N)
    ]
    full[0], full[-1] = (-16384, 16383), (16383, -16384)
    return [impulse, tone, full]


def write(seed: int, root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    stimulus = frames(seed)
    expected = [transform(frame) for frame in stimulus]
    for name, width, series in (("input", 15, stimulus), ("expected", 21, expected)):
        with (root / f"{name}.hex").open("w") as output:
            for frame in series:
                for sample in frame:
                    print(
                        f"{pack(sample, width):0{(2 * width + 3) // 4}x}", file=output
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=73)
    args = parser.parse_args()
    write(args.seed, args.out)
