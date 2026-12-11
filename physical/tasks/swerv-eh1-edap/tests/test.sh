#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:d608c5c3fdb0e684e5bfbbd8048258933ca02e37ccba4d7b40516326c6c302d1 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
