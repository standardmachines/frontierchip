#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a2417fa6b92ec7bd6cbaa9c96cb28b33fedd3e52118e060d8b9f2ca8694e96b6 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
