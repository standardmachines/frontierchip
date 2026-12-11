#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:cc60c8d7c7d979a6c3eac660767aab31935f6ac37854f74abf90649bbe10d03b --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
