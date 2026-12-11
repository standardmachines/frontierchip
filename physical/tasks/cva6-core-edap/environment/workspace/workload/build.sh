#!/usr/bin/env bash
# Build the flat little-endian boot image with an LLVM RISC-V toolchain.
set -euo pipefail
assets=$(cd "$(dirname "$0")" && pwd)
out=${1:?pass an output directory}
mkdir -p "$out"
"${LLVM_MC:-llvm-mc}" -triple=riscv32 -mattr=+m -filetype=obj "$assets/boot.S" -o "$out/boot.o"
"${LD_LLD:-ld.lld}" -m elf32lriscv --no-relax -Ttext=0x80000000 -e _start "$out/boot.o" -o "$out/boot.elf"
"${LLVM_OBJCOPY:-llvm-objcopy}" --only-section=.text -O binary "$out/boot.elf" "$out/boot.bin"
