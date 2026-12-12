#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:5535c0c2bb93abd158f0e144ff2082ad8e932db4e3829cf8b81f799d206a4975 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
