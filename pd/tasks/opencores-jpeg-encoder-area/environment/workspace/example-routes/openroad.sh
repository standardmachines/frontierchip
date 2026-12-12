#!/bin/sh
# Start from the issued JPEG floorplan.
set -eu
utilization=${1:-80}
case "$utilization" in
    80) ;;
    *) echo "the issued seed is 80" >&2; exit 2 ;;
esac
test "$#" -le 1
bash ./route.sh "$utilization"
cp "./openroad-$utilization/routed.odb" ./routed.odb
