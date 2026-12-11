#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:c1f20f105929a6cbf400defb98b476e6c081648cba411ee39db2ad69f91c0fc4 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
