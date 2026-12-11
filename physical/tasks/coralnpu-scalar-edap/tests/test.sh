#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:213663b3c7c3f402d8a7d95bbca0ea539316c67f75fd9b7103614386d0580026 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
