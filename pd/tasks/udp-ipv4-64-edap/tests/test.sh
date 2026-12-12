#!/bin/sh
set -eu
exec python3 -I -m environment.design_harbor_routed_verify --package-id sha256:66817789d513f9a953c6f0b5371548034fa26252a3e7964f81401e93c220fd7f --judge-tool openroad --max-bytes 4294967296 --timeout-seconds 10800
