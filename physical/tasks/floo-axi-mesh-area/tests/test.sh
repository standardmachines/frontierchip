#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:8d58f30d6b5b328376e7013bb6d7851771937d3ecd91c0946b317427007736d0 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
