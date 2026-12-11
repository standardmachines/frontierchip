#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:819d2f1f0aaf83c76db980c36422a2b39530f0f85eceab7f0839c9a09ad8edfe --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
