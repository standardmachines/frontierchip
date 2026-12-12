#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4aed71c1e42b612eef183a4cd75265894f45bc31515ccbb6dbf7c385f260f65c --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
