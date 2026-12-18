#!/bin/sh
# geng report proofs over the whole program (docs/vt-core.md §VC58, §VC64): the
# application as app/linux builds it, held to corpus/checks/baseline.tsv.
# A fallback that can run and is neither marked `meant` nor on the list,
# an open check, a stale mark or an unused reason fails it. The unit gate
# (harness/units.py) runs it so.
#
# It compiles against puritty's patched xcb-imdkit, which app/build.sh builds
# into vendor/xcb-imdkit: in a fresh checkout, run app/build.sh first.
#
# usage (from puritty's devbox, which has the C libraries' pkg-config):
#     scripts/checks.sh                   held to the baseline
#     scripts/checks.sh --update          the baseline written again
#     scripts/checks.sh --json FILE       the report as JSON too
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT/app/linux"
R=${GENG_LANG:-/home/gram/prj/geng-lang}
C=$R/compiler
if [ ! -d ../../vendor/xcb-imdkit/puritty/lib/pkgconfig ]; then
    echo "checks: vendor/xcb-imdkit is not built yet: run app/build.sh first" >&2
    exit 1
fi
I=$(realpath ../../vendor/xcb-imdkit/puritty/lib/pkgconfig)
PATH=$R/.devbox/nix/profile/default/bin:$PATH \
GENG_BIN=$C/geng GENG_STD=$R/std GENG_DEP_ERRORS=1 \
GENG_PKG_CONFIG=$(command -v pkg-config) PKG_CONFIG_PATH=$I:$PKG_CONFIG_PATH \
    exec node $C/app report proofs Main --baseline ../../corpus/checks/baseline.tsv "$@"
