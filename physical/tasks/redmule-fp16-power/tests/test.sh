#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:e9d06925dccb49efe1ad76dd435061fa8b73c26d63fcfe3cdf7067ecdd093b47 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
