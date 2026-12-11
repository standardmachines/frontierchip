#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:358d5fc70461783188f6d4c6d8b64697edbc11440684f3e150d2f7f2066ef4b6 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
