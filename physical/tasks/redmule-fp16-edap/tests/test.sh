#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:1861c0884f62b16262c312eea7c1279d248863bce0e67457f7660a587c7765a9 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
