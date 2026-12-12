#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4f2ccc6900c35cdf1f4547e72bca82e5599c5812a095924eb5421930ad3e6972 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
