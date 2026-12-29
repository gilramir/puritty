#!/bin/sh
# Builds core-bench, the core timed on the throughput inputs
# (docs/vt-core.md §VC7), with the Geng and the clang puritty is built
# with (scripts/geng-toolchain.sh), and the passes bench/compare measures
# the probe with. CORE_BENCH_OUTPUT names
# another file to build, and GENG_CFLAGS reaches the C compiler after its -O,
# which is how perf.py --layouts builds the same core with other frames.
set -e
cd "$(dirname "$0")"
PURITTY=$(cd ../.. && pwd)
. "$PURITTY/scripts/geng-toolchain.sh"
GENG_CC=${GENG_CHECKOUT_CC:-${GENG_CC:-clang}} NIX_HARDENING_ENABLE= \
GENG_CORE_PASSES=specialize,foldspec,transient,arraypop,mono,inline,float,floatin,mutual,case,tailcall,inplace,drop,appends \
  geng make Main --output="${CORE_BENCH_OUTPUT:-core-bench}" "$@"
