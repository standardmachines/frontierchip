#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:bf7f4ee8c1c1d5895adaa1bf359d3adbb322d4e5f2f951e68c174f753bc8b0b8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
