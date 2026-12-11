#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4d70ca02d6f43ecb030b0072979105628a8bdd403b2e9db2651a068c1defa55c --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
