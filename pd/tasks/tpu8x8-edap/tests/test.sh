#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e37439793a532f4c97097e87c875f477f930723e52bf7d11f0eeb59ab931db9c --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
