#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:0ef61dc14348ec242dc1c65d00e18294d82817d0d48faa30627aa44e4c754f58 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
