#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:b7537d28af20d83b296422cf5c84fc29736765df46d6df490151974627f5db3f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
