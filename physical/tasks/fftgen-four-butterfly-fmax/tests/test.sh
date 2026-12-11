#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:7cc5d4310e9694fbe7ba1aee0ccc9716156eb8734e21f717d576a12f0a24c611 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
