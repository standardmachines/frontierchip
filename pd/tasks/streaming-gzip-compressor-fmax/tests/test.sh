#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:6708699dc03a6fbeae0ad4e2ea370e29c47988ba3a3d0cf930f3220a391bd4db --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
