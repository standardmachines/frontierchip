#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:3e56e75435f3e4e7e681c773579011d33a17c43bc4aa6d5fa7c5d35c6a906fd4 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
