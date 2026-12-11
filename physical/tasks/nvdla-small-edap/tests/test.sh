#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:2b7f957b7e8702d157200900e7408196ff1420bd829c400e67a1543160ec4ffb --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
