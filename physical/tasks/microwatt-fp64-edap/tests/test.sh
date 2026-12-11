#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:53cac5858887786eae88bd01602304713f806ecd86432bb0545ec7b934d27cd9 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
