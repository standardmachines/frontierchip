#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a44f793781c38370323e359f37b6083dee565ea846718ffea2417a80e31ba401 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
