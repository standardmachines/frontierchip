#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:607c82b632f3f9084369b524bee35fbadfcd21485fad7ed56f64de362834fa28 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
