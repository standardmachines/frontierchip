#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:4db316caa63f0a816d795bde79517826e3a45c26327ea9eb97f70fdafe95eb30 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
