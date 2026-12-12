#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:1d60007f6f9a74874a8dd6e3e47a423576a4337475c07f284c8bea6176d36a22 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
