#!/bin/sh
# Both participant images ship Icarus and its matching Python/VPI in one suite.
set -eu
export PATH="/opt/oss-cad-suite/bin:$PATH"
suite_bin=$(dirname "$(command -v iverilog)")
unset PYTHONOPTIMIZE
exec "$suite_bin/../py3bin/python3" workload/replay_graphics.py
