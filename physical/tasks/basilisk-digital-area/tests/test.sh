#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:ace7f1f5aa5498b80f6aa35327c25a9549fafb5f7ced1a69b0322f25def05650 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
