#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4e6fc6a15702ea90d8232832aa3882ade3057af5ecfafdd3254ce2c51b331c8c --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
