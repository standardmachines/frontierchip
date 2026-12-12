#!/bin/sh
set -eu
exec python3 example-routes/asap7/route.py openroad "$@"
