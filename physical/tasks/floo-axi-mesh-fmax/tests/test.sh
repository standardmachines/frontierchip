#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:2d0361a7e488d2e406900852dfacc83d1af274ececaf70fb3f1fa16bef463114 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
