#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:dd140ee5822b936ecba686ec1f175db321300fef456d584021e09bf4a38406e8 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
