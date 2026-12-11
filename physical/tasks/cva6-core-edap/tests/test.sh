#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b02a4b4c8367d3dd98ccfded421c96b495f76625bc8f6af6d403599e7032ca36 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
