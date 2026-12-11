#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b1548c6bbf743d35c5377fb2456fbe6a2db6b59218ecc9566e1fae38d096c1cf --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
