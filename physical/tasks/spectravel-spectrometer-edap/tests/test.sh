#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:ed0422463980e6c86e83346e0047a1efc6809c4a59ae095dc07ee28496716c67 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
