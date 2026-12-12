#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:bac692466193b9bf7a0cdc186380133b3560c47889528abc05f9174403382a78 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
