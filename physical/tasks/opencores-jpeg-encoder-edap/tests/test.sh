#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:3aac88feb772f5b6fed08fddb730cc1421bc69ba12e973be0b315ab52f2a2e51 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
