#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:48183d1a7cc495c050efd7a8b0d2aea0a3a5ff8719c68f664d81c7a2d4a62d7d --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
