#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:962ed6fec77e959471bed728d6d2b5e32a0aa629ad7486dc748ffad82b6f203b --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
