#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:f9743d6045e500da3fe3c5c53907a40b0299a79bd90db89b6568183769f77f35 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
