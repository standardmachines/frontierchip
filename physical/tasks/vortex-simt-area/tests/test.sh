#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:40c3ed85db28b8c2ca866aec84da5dd6f3d2c29b1d2d6a926bec02398258701a --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
