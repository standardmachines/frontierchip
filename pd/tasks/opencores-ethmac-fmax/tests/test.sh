#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:74edee3398b94705d8365e22a9a4b1e923f4e102539398d42b1386762d09f04f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 7200
