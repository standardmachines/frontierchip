#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:8e61c96fa9f073158b517834217195a7c664203ffb15cf7337e7bed7063e54a4 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
