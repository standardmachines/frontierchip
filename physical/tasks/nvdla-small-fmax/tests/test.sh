#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:33965565e1467116bfc9a5f3d592369e7874855c71937077c9eb5c16c836c7a8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
