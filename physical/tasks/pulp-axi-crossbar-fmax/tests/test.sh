#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:cdb89f9e09edf59050a392441bdff34f94f6f7b312ac7b0b20fac694fe1ae394 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
