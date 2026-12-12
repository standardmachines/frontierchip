#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:80d93ccf4214163cd641c8600d534cf2c2e791cf6b98e5854cc4ea8c22220491 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
