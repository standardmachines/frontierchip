#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e09d2e99dffd1b811e460098828611d1c0e1617f9e62a6ff143f02d4eb55d88a --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
