#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:89ad7f95ab900d50fb2bf09096765eae22f1d281ba88617f1a532b458a98876e --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
