#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:c4bcaaee3bb4a0c0a44d7dbfa7df3a22e486e0ccabf872b65c0fc43984a3c307 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
