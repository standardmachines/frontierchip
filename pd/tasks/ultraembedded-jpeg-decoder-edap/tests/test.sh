#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:6fd213bc2a4e5745978fd27c1df5852e3ad129114fc2fe0e15f7df4b19df559b --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
