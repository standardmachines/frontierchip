#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4ff17c01777459095105f395290d118614c6343e76793ca77f0963a350ec8e2a --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
