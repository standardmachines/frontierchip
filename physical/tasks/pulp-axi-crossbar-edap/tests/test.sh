#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e729396cad1717a032d145e40110a691ecc86de1bc249839e541daaa5b04db15 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
