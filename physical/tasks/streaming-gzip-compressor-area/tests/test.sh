#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4c92a66bbb315928827b0b6763a087fe53a0e0981ef2e3b4d52636fe8f96fa6d --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
