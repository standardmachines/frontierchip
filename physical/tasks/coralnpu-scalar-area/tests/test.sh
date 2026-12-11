#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e5b9d85c680206483f2d9066baa08064f88e7c866daa02468573ac4727896eb7 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
