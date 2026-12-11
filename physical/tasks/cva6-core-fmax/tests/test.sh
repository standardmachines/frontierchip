#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:0df96d5dee4cf9b15afe9a39f6801d03b3f5b053d897ceae987812c224829827 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
