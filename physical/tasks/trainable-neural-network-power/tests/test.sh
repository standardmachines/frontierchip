#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:c862d4d2616100e39d0537ee81052477c1f6ef5e605b7e5f0ade0afeef693233 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
