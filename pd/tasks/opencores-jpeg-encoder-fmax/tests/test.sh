#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:d216881f3f74885fba63d15c878bd24d6bfeb78f606f1b31d79956678a134894 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
