#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:580bf11aa024fcbb4a7b76700d62e3e80ae5110520332051e7e8e7aef333c819 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
