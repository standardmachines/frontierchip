#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:052581d08c8b4f1ab717cc2071aae7b42fd0c9b22d1f8764409567a0ef24266f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
