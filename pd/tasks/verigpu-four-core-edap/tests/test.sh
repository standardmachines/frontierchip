#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:f956d100c5b77246091997ba5b47cb77fd529b683396c4eadca34a33516e813f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
