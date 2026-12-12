#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:03837a412144615a4620bc8313106c1e5de76f6efba2fa24617faad7b4ffe2b8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
