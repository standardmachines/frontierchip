#!/bin/bash
# Continue stock ORFS from one of the public seed ODBs.
set -euo pipefail
unset MAKEFLAGS MFLAGS MAKELEVEL
util=$1
case "$util" in 80) ;; *) echo "the issued seed is 80" >&2; exit 2 ;; esac
project=$(pwd -P)
flow=${ORFS_FLOW:-/OpenROAD-flow-scripts/flow}
work=$(mktemp -d "$project/openroad-$util.XXXXXXXX")
result=$work/results/nangate45/jpeg/base
mkdir -p "$result"
cp "$project/floorplan/initial-$util.odb" "$result/3_2_place_iop.odb"
cp "$project/mapped.v" "$result/1_synth_lec.v"
python3 - "$result" <<'PY_CLOCK'
from pathlib import Path
from runpy import run_path
import sys
source = Path("constraints/1000ps.sdc")
work = Path(sys.argv[1])
sdc = run_path("example-routes/participant_clock.py")["bind_sdc"](source, work, None)
(work / "2_floorplan.sdc").write_bytes(sdc.read_bytes())
PY_CLOCK
for stage in do-3_3_place_gp do-3_4_place_resized do-3_5_place_dp do-3_place do-cts do-route do-6_1_fill do-6_1_fill.sdc do-6_report; do
    make -j1 -C "$flow" "$stage" "DESIGN_CONFIG=$flow/designs/nangate45/jpeg/config.mk" "WORK_HOME=$work" "NUM_CORES=${NUM_CORES:-4}" "OPENROAD_EXE=$(command -v openroad)" "YOSYS_EXE=$(command -v yosys)" "TECH_LEF=$project/tech.lef" "SC_LEF=$project/cells.lef" "LIB_FILES=$project/cells.lib" "RCX_RULES=$project/rcx_patterns.rules" "SDC_FILE=$result/primary.sdc"
done
test -f "$result/6_final.odb"
test -s "$result/6_final.odb"
cp -L "$result/6_final.odb" "$work/routed.odb"
mv "$work/routed.odb" "$project/routed.odb"
