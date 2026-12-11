#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:8d783b6738b592aba201879afc72ee93bb099b3ec312227fa968e1c8de3c3c0e --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
