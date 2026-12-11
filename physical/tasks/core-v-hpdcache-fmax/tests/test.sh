#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:dbba2c753bfc9e8d4665f9a2b91681d3937ed2b31d7031ee814be77e16e9daf0 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
