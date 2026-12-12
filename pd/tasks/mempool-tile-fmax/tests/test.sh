#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e70c2acddda9f9d46e13172b06a6094e0c13d8ea53de850dfad367756c07b118 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
