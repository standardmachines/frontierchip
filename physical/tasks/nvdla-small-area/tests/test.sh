#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e66085f66fac67eb3ab12e925777223360bb2ea79d740bc00eac8faf8ffa1647 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
