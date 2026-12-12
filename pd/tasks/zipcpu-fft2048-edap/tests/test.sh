#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:8ea9eaa08fcd713b3c189cfb1ef6cd77189bf666f4daf73409fdf4c3ab4d8e1e --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
