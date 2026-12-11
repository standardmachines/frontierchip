#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:76ab795d82aad03359a815ca2c7059a2b4a99778c19b6902fc95a29c1a76eeb5 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
