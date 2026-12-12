#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:19e0733689b70f61ec6fbc752c85dc58ce14838c5140b2a919166e39c29a4e71 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
