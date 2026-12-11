#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:584b3c46d9ed2071f9712913b1e1fad6b26e15619f20315f0a0489b9dac756f9 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
