#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e3404272ca83837758321c721c59fe6ae6acbea272b5f45cb22dd7f4082476f8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
