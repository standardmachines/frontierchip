#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e07f0ec22dd21ab3ed83268dea538df379b11ed0d89e807eaa8db2fed1890167 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
