#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:9322d3f3dc43c927f8f539c3850b1c0127320327993847b2ed892f4ee455654d --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
