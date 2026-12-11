#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:15d27d8da6d07190f0d7f5741dbaf03ef0677325803de1050b51a95ee8cc699a --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
