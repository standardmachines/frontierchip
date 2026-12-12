#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:dbded272b4d4357e41d47d9dd0b08a0444525864f9f8feef218284e670bd2ad6 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
