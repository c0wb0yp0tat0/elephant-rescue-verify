#!/bin/sh
# seat-launch.sh — detach the door run so it survives the ssh close.
pkill -f run_dual_purpose 2>/dev/null
sleep 1
rm -f ~/hybrid-kit/door-seat.log ~/hybrid-kit/results/*.json
cd ~/hybrid-kit || exit 1
setsid sh kit/RUN.sh > door-seat.log 2>&1 < /dev/null &
echo "launched pid $!"
