#!/bin/sh
# Run from the generated public directory. The time unit of core_half_ns is ns.
set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
iverilog -g2012 -grelative-include -DFUNCTIONAL -DUNIT_DELAY= -s xgcd_workload \
  -P xgcd_workload.CORE_HALF_NS="${CORE_HALF_NS:-50}" -o "$work/replay" \
  -f workload/cell-models.f mapped/netlist.v workload/jtag_workload.sv
vvp "$work/replay" +inputs=workload/inputs.hex +trace="$work/output.hex"
python3 workload/workload.py check "$work/output.hex"
printf '%s\n' 'XGCD verified six JTAG completions and signed Bezout identities'
