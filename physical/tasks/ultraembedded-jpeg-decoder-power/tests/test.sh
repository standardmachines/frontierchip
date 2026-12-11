#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:76c414470c5661d12351a958007ce9cdff2051fb6c3e28c373d617b5b1025704 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
