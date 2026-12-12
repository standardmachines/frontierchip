#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:071b6df0c876fd85a7d66cbbb75d41d8857d4516e79b604294761baee510d390 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
