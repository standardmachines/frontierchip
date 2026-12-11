#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:9b47664b0c3f37e5079d3da3bc54a583acb7cd7b7844693ec9ec8d4832e481e5 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
