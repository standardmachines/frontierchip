#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:0f1ad5f892cbb4456d32a8583406db8f137d0e1716a11e52d46126090cfef9c0 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
