#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:32d25e36ed946d97af044a7879b23a5401279c03bea61a20a78b60b4dad74fdc --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
