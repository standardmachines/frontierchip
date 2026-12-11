#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:f9b7ed19bd07e4c5f3ecd933eaba7c4cf194a2f403d81c4810d018ada52fbb64 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
