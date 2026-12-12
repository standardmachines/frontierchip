#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:faebec176a8acd95d9a645eee026f2341c757f63a9bc5d2ecd09cefab13697eb --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
