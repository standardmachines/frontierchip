#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:a4bf3b30595d33ddf20927b412132b3143d560be7ea58c62907b928e7fce2f6b --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
