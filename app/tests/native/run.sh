#!/bin/sh
# The application's unit tests as a native program (geng-lang m1b-test.md
# §TS11): the suites ../run.sh runs on node, built as app/build.sh builds
# puritty (its passes, scripts/geng-toolchain.sh's Geng and C compiler, the
# X11 package's libraries) and run by test-runner-os. Its arguments are the
# runner's, e.g. a glob of the tests to run.
set -e
cd "$(dirname "$0")"
PURITTY=$(cd ../../.. && pwd)
. "$PURITTY/scripts/geng-toolchain.sh"
CC=${GENG_CHECKOUT_CC:-${CC:-cc}} ../../../packages/x11/build-imdkit.sh >/dev/null
I=$(realpath ../../../vendor/xcb-imdkit/puritty/lib/pkgconfig)
rm -f tests
if [ -n "$GENG_CHECKOUT_CC" ]; then
    GENG_CC=$GENG_CHECKOUT_CC
    NIX_HARDENING_ENABLE=
    export GENG_CC NIX_HARDENING_ENABLE
fi
GENG_PKG_CONFIG=$(command -v pkg-config)
PKG_CONFIG_PATH=$I${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}
PKG_CONFIG_PATH_FOR_TARGET=$I${PKG_CONFIG_PATH_FOR_TARGET:+:$PKG_CONFIG_PATH_FOR_TARGET}
export GENG_PKG_CONFIG PKG_CONFIG_PATH PKG_CONFIG_PATH_FOR_TARGET
geng make NativeTests --output=tests >/dev/null
exec ./tests "$@"
