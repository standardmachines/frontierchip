#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:23f0501fb929c0a1369048626eddb5140dad622dab910f0215350f865b769fe8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
