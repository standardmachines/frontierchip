#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:00ac41754d8fa7022f02f396f2afda63380ed39f5983d85820c74665445bc4c1 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
