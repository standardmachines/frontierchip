#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a3635f33bea02a0540fbb104993155a91ace31e92d3952045fdd35e135f22da5 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
