#!/bin/sh
set -eu
exec python3 -B routes/route.py openroad "$@"
