#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:17201d5638a629a054a2ca475ffc0bc1b6da0c623a4b85b3b719513793b7b1fa --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
