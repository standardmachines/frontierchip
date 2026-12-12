#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a5273a6d1683510aa23553bfe6cb88e3113adfb87a2bcda60108c817ca3e30d8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
