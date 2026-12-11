#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:c9a4b95e84ef9923ed322bfb6ff9ab4b047b2dd4d65909a1b5d7670698343695 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
