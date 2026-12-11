#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:1d42e34d39b96f5c6a55069ecd97f258046f5f12a951d8cbd769c37f0188cece --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
