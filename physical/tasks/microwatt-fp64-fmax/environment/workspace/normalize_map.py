"""Canonicalize Yosys source spans in escaped Verilog identifiers of the Microwatt map."""

import argparse
import re
from pathlib import Path

ESCAPED_ID = re.compile(rb"\\[^\s]+")
FILE_SPAN = re.compile(
    rb"(?<=\$func\$)(?:[^\s$]*?/)?(flow/designs/src/microwatt/[\w.]+\.v:\d+\$)"
)


def canonical_map(source: bytes) -> bytes:
    """Verify a bijection on names and reverse it to check every connection and other byte."""
    names = {m[0] for m in ESCAPED_ID.finditer(source)}
    renames = {name: FILE_SPAN.sub(rb"\1", name) for name in names}
    inverse = {new: old for old, new in renames.items()}
    if len(inverse) != len(renames) or not any(FILE_SPAN.search(n) for n in names):
        raise ValueError(
            "expected unambiguous source spans in the mapped net identifiers"
        )
    result = ESCAPED_ID.sub(lambda m: renames[m[0]], source)
    if ESCAPED_ID.sub(lambda m: inverse[m[0]], result) != source:
        raise ValueError(
            "renaming failed to preserve the original Verilog token stream"
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_bytes(canonical_map(args.source.read_bytes()))
