#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:88771ab6e9dac86555717f65a4bf5551d164cd05adbea6fba4486128651e96e8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
