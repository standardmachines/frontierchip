#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:7188098f504596dbd1d80beb41a157bf42bfa1a8c5ee362209f85a7788ff5a23 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
