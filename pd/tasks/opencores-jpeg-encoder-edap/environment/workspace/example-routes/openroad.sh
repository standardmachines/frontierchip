#!/bin/sh
# Start from the issued JPEG floorplan.
set -eu
if [ "${1:-}" = 80 ]; then shift; fi
period=$(python3 example-routes/participant_clock.py "$@")
export FC_PRIMARY_PERIOD_PS="$period"
utilization=80
case "$utilization" in
    80) ;;
    *) echo "the issued seed is 80" >&2; exit 2 ;;
esac
bash ./route.sh "$utilization"
cp "./openroad-$utilization/routed.odb" ./routed.odb
