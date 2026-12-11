#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:6d3b78e7e50f8349d5d344a98d021234c2fec15d8d617dd64a5aac6fea7be9ea --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
