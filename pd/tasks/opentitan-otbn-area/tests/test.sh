#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:f4fb5e24ec956ca7a8d72bd821c49f90e582500171766fe291b7b5e9985b6797 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
