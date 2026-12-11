#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:82789642ae15f42a218a5757bee2534d4d3d923d545f591f4d5750a751d945af --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
