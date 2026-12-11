#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:79cd182e0763e499a5d4152609881307cb4ad2cc63e46a9de190a1e73311bb36 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
