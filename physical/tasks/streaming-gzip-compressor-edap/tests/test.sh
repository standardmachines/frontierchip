#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e1ea0a43a179f1c361917b99706009579eb5bf2ed8b2f0204608a33325efc4df --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
