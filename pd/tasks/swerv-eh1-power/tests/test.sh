#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:3e2b9a90a5533c3ea07caef63a55b2f97c07ce299624f3f3ea8507f8c9507421 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
