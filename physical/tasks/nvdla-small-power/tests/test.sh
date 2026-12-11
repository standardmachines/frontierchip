#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a46705d4d443976164d92ed2a11cf4146db5709c4d940c67694dcc35c43556df --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
