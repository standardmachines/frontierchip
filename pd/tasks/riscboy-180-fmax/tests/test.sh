#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a6996da5538589486e3ad7b0e184d36690473fc1a667f8f18b2e35d0c7fe4608 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
