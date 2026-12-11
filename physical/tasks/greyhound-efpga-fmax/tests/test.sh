#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:822b741541cef85247fae489c99acf5101da17ebba6a71da6062cc6c44724f95 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
