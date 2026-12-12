#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:6d20dead974f483d876017ba51a0f00e2084497bcc59ef009899f820b4242aab --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 14400
