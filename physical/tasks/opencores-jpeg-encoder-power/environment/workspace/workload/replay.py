#!/usr/bin/env python3
"""Replay a JPG1 image on jpeg_encoder and compare the valid coefficient stream to the public RTL."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def simulate(sources, compiler_args, work, stem):
    exe = work / stem
    subprocess.run(["iverilog", "-g2012", "-s", "tb", *compiler_args, "-o", exe, ROOT / "workload/testbench.sv", *sources], check=True, cwd=work)
    result = subprocess.run(["vvp", exe], check=True, cwd=work, capture_output=True, text=True)
    tokens = [line for line in result.stdout.splitlines() if line.startswith("TOKEN ")]
    if not tokens or any("x" in token.lower() or "z" in token.lower() for token in tokens):
        raise RuntimeError("empty coefficient stream or undefined token")
    return tokens


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--netlist", type=Path, help="optional routed gate netlist")
    parser.add_argument("--cells", type=Path, action="append", default=[], help="simulatable Verilog cell models for the netlist")
    args = parser.parse_args()
    if bool(args.netlist) != bool(args.cells):
        parser.error("supply --netlist and one or more --cells together")
    src = (ROOT / "workload/sample.bin").read_bytes()
    width, height = struct.unpack_from("<HH", src, 4)
    if src[:4] != b"JPG1" or not width or not height or width % 8 or height % 8 or len(src) != 72 + width*height:
        raise ValueError("invalid JPG1 sample")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        pix = [src[72+(row+y)*width+col+x] ^ 128 for row in range(0,height,8) for col in range(0,width,8) for y in range(8) for x in range(8)]
        (work/"pixels.hex").write_text("".join(f"{v:02x}\n" for v in pix))
        (work/"table.hex").write_text("".join(f"{v:02x}\n" for v in src[8:72]))
        args_common = [f"-DPIXELS={len(pix)}"]
        gold = simulate(sorted((ROOT/"rtl").glob("*.v")), [*args_common, "-I", ROOT/"rtl/include"], work, "gold")
        if args.netlist:
            actual = simulate([args.netlist.resolve(), *(p.resolve() for p in args.cells)], args_common, work, "gate")
            if actual != gold:
                raise SystemExit(f"coefficient mismatch ({len(actual)} accepted tokens, expected {len(gold)})")
        print(f"{len(pix)//64} image blocks, {len(gold)} valid coefficient tokens")
        if args.netlist:
            print("All routed tokens matched the public RTL.")


if __name__ == "__main__":
    main()
