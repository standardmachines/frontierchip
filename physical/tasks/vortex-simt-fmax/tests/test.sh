#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:089aef1183b4914985ddb973d8623f3b4aa8c8d71aa3d0e97ed38f11fe2849e9 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
