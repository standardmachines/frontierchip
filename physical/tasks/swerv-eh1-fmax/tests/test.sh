#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b84cdb4da72be29c4565786f2e810f524913b17a7938b6f7ec99e91f30f3be4f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
