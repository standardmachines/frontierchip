#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
iverilog -g2012 -s tb -I "$root/rtl" -o "$scratch/packet.vvp" "$root"/rtl/*.v "$root/workload/packet.sv"
cd "$scratch"
vvp packet.vvp +seed=3 +period_ps=2000 +NO_VCD
