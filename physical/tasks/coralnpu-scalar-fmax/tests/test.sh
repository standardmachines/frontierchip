#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:707631829744c2ae1ac0502b69e6b7d2dba4881a8a594a505bff6daeb6e66f97 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
