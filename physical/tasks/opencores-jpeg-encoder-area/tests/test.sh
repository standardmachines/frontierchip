#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b01d6d30bb2691aae1b3b0f632d04cb5ecf942b103ee762995f3135bc7d6c55a --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
