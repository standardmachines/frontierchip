#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:87538c490514a47eb5f485fdd5773444b5d6690dfb8be160b296b41c5fe495bb --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
