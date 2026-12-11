#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a4037ff2d5cd7cf6760601fc9ff9ae95f16f48282bc519180a70ef34ff41cca6 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
