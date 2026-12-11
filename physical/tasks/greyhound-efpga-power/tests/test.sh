#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b198c814c816b5a85bbfbc72c0b3e0439cf15904f2c7a4cd85c61e6e2d812bd9 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
