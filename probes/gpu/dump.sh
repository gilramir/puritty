#!/bin/bash
# dump.sh FILE RESULT: wait, then cat FILE, timed
sleep 3
t0=$(date +%s%N); cat "$1"; t1=$(date +%s%N)
echo "dump $(basename $1) ms $(( (t1-t0)/1000000 ))" >> "$2"
