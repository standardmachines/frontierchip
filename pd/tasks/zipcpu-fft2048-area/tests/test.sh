#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:ea48e09a3edbad7b2259a910f880a5cb003110c4da3a4525788964ff995e7048 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 18000
