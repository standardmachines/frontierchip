#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:951917d9c3ac50d36ee5c1296c874f613e5ada7c08f59042324ec706ae256423 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
