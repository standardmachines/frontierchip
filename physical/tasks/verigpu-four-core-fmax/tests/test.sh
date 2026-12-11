#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:3a735140fcf6cd7d0b1b5ec12790075582d8ba6509b7b0c81c146497607de686 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
