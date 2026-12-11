#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:60b2156b1517f94a7abb94c6b2715365bc11b85aed95a149459b8de75cdff54b --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
