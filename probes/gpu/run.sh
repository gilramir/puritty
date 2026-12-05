#!/bin/bash
# The renderer's cost today at 4K (docs/gpu.md GP2): one puritty window on
# the local X display, a workload inside it, and the CPU of puritty and of
# Xorg, with the GPU's busy share sampled from sysfs.
#
#   run.sh LABEL N PACE COLS ROWS
#
# runs `blastx N PACE` (N whole screens, PACE ms apart) in a window of
# COLS by ROWS cells (puritty keeps it within the screen); CMD replaces the
# workload, as `CMD="dump.sh FILE result.txt"`; CAP is the glyph cache in
# MB (8 when unset); PURITTY is the build (~/puritty-test/puritty).
# Run where this file is, with blastx built: cc -O2 -o blastx blastx.c
set -e
D=$(cd "$(dirname "$0")" && pwd); L=$1; N=$2; P=$3
mkdir -p $D/home/.config/puritty
printf '[window]\ncolumns = %s\nrows = %s\n[font]\nglyph_cache_mb = %s\n' $4 $5 ${CAP:-8} > $D/home/.config/puritty/config.toml
XP=$(pgrep -x Xorg | head -1)
xs() { awk '{print $14+$15}' /proc/$XP/stat; }
gpu=$(ls /sys/class/drm/card*/device/gpu_busy_percent | head -1)
x0=$(xs)
HOME=$D/home DISPLAY=${DISPLAY:-:0} XAUTHORITY=${XAUTHORITY:-$HOME/.Xauthority} X11_STATS=1 \
  /usr/bin/time -f "puritty cpu user %U sys %S wall %e maxrss %MKB" \
  timeout 150 ${PURITTY:-~/puritty-test/puritty} -- ${CMD:-$D/blastx $N $P $D/result.txt 3} 2> $D/err-$L.txt &
pid=$!
busy=0; k=0
while kill -0 $pid 2>/dev/null; do b=$(cat $gpu); busy=$((busy+b)); k=$((k+1)); sleep 0.1; done
x1=$(xs)
echo "== $L: xorg cpu ticks $((x1-x0)) (1/100 s); gpu busy mean $((busy/(k>0?k:1)))% over $k samples"
tail -1 $D/result.txt
grep -E "^x11:|puritty cpu|dpi" $D/err-$L.txt
