#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:8902089cc559ee8edb1422145f4602ef51db752524e6401aebf8eb51d9a4a224 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
