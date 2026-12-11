#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:52916f5dcb0b1a63628cae5dda6163a88461483dbf23b25aef9002a29dc0035c --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
