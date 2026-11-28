#!/bin/sh
# Trains the profile for a profile-guided build of puritty (docs/vt-core.md
# §VC54, geng-lang m4-profile.md §PF12): core-bench built with
# --profile-generate and run once over each throughput input and over a
# shell session fed and resized (session.py, VC84), which writes
# core-bench.profile/; then core-bench built again plainly, since perf.py
# holds the plain build's instructions to the record. Then
#
#     app/build.sh --profile-use=$PWD/harness/bench/core-bench.profile
#
# builds puritty with it. The training runs vt alone: the renderer and the
# X11 code are compiled as they would be without a profile.
set -e
cd "$(dirname "$0")"
INPUTS=${1:-../../.harness-work/perf/inputs}
# the profile starts empty: its .profraw is named for the binary and a run
# adds to it, so an earlier training's counts would be kept beside this one's
rm -rf core-bench.profile
./build.sh --profile-generate
for f in "$INPUTS"/*.txt; do
    ./core-bench "$f" >/dev/null
done
# and a shell session, none of the measured inputs, fed and then resized
# twenty times, with the default scrollback and an unlimited one, so that
# the resize paths are not taken for cold (VC84); PGO_TRAINING=throughput
# leaves it out, as the training was before
if [ "${PGO_TRAINING:-}" != throughput ]; then
    S=../../.harness-work/perf/training/session.txt
    mkdir -p "$(dirname "$S")"
    [ -f "$S" ] || ./session.py "$S" >/dev/null
    ./core-bench "$S" >/dev/null
    ./core-bench "$S" resizes 20 80 50 >/dev/null
    ./core-bench "$S" resizes 20 80 50 2000000000 >/dev/null
fi
./build.sh
echo "trained on $(ls "$INPUTS"/*.txt | wc -l) inputs${PGO_TRAINING:+ ($PGO_TRAINING)}, and the session unless PGO_TRAINING=throughput: $(pwd)/core-bench.profile"
