#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b3ae7a3ef9af40e63664027205e56f2500d44de4262883ac12a5e3eca0eb88c2 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
