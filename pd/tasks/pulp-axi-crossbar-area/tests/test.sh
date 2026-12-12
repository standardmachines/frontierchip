#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:14720307bc182831edd5de53ec424e84556c3be30ae241b44c05963adecc8de3 --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
