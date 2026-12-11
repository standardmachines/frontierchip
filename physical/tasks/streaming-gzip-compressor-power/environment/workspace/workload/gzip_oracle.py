"""Certify complete streaming-compressor outputs with independent standard software decoders."""

import gzip
import struct
import zlib

SIZES = (512, 257, 4608)
SEED = 0xC94D2A17


def payloads(seed: int, sizes: tuple[int, int, int]) -> list[bytes]:
    """Return periodic, sparse and incompressible members from the published stimulus."""
    result = []
    for packet, size in enumerate(sizes):
        state = seed
        data = bytearray()
        for offset in range(size):
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= state >> 17
            state ^= (state << 5) & 0xFFFFFFFF
            if packet == 0:
                byte = 0x20 + offset % 96
            elif packet == 1 and offset % 19:
                byte = 0
            else:
                byte = state & 0xFF
            data.append(byte)
        result.append(bytes(data))
    return result


def certify(streams: list[bytes], originals: list[bytes]) -> None:
    """Check Gzip boundaries, DEFLATE content, trailer CRC and size independently of the RTL."""
    if len(streams) != 3 or len(originals) != 3:
        raise ValueError("expected three complete gzip members")
    for stream, original in zip(streams, originals, strict=True):
        if stream[:4] != bytes.fromhex("1f8b0800") or len(stream) < 18:
            raise ValueError("unexpected gzip header")
        decoder = zlib.decompressobj(wbits=31)
        if decoder.decompress(stream) + decoder.flush() != original:
            raise ValueError("incorrect decompressed payload")
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError("incomplete gzip member or trailing bytes")
        if gzip.decompress(stream) != original:
            raise ValueError("gzip round trip failed")
        if struct.unpack("<II", stream[-8:]) != (zlib.crc32(original), len(original)):
            raise ValueError("CRC32 or ISIZE mismatch")
    types = [(stream[10] >> 1) & 3 for stream in streams]
    if types != [1, 1, 2]:
        raise ValueError(f"unexpected fixed/dynamic DEFLATE coverage {types}")
