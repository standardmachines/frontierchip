#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:d4af05533b2e0b2c9e2752884d38f4e80ec4bb70355d022075d2203b271fac98 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
