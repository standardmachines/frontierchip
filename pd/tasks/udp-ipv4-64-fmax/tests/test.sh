#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:7572d0a431ca2f5d64b69d5a6de1cd3d7b29279db86ce1cf0232c3dd9e079878 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
