#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:2c8c0f6e8d7d075df6540583ad418a04a8be6375476ed8cfc4d717fc2ad2d095 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
