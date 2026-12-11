#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:ba80c03bd22954fc5289436b05ed8583b01694169aead374e01d5fcd78bd0b4e --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
