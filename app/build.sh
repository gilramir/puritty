#!/bin/sh
# Builds puritty for Linux (docs/renderer.md §R10; app/linux is its
# manifest over app/src, docs/windows.md V55), with the passes
# harness/bench/build.sh builds the core with, which are the native
# default. The Geng is scripts/geng-toolchain.sh's: an installed release, or
# a geng-lang checkout's, with a checkout's clang or the system's C
# compiler. The C libraries packages/x11 links come from puritty's devbox,
# or from the system's development packages (README.md, Building).
set -e
cd "$(dirname "$0")/linux"
PURITTY=$(cd ../.. && pwd)
. "$PURITTY/scripts/geng-toolchain.sh"
# xcb-imdkit with puritty's patches (V44), linked by its own name, compiled
# by the checkout's clang when there is one
CC=${GENG_CHECKOUT_CC:-${CC:-cc}} ../../packages/x11/build-imdkit.sh
I=$(realpath ../../vendor/xcb-imdkit/puritty/lib/pkgconfig)
# libpulse-simple for the sounds, from the pkg-config the build links with,
# so one its loader can load: in the devbox nix's, not the system's
# (docs/sounds.md SN6); said when it is not there, since the build then has
# no sound (the code review's X27)
P=$(pkg-config --variable=libdir libpulse-simple 2>/dev/null || true)
P=${P:+$P/libpulse-simple.so.0}
[ -n "$P" ] || echo "app/build.sh: no libpulse-simple from pkg-config: this build plays no sounds" >&2
# Nix's wrapper's hardening is off (geng-lang D500: its -fwrapv hides a
# signed overflow from the UBSan gate); what of it this program wants is
# asked here instead, without -fwrapv: canaries, checked copies, stack
# clash probes, and relocations read-only after start. Measured on the
# core's bench: at most 0.1% more instructions, 1% more cycles (the code
# review's X27, renderer.md R34).
H="-fstack-protector-strong -D_FORTIFY_SOURCE=2 -fstack-clash-protection"
HL="-Wl,-z,relro,-z,now"
if [ -n "$GENG_CHECKOUT_CC" ]; then
    GENG_CC=$GENG_CHECKOUT_CC
    NIX_HARDENING_ENABLE=
    export GENG_CC NIX_HARDENING_ENABLE
fi
GENG_PKG_CONFIG=$(command -v pkg-config)
GENG_CFLAGS="$H ${P:+-DPURITTY_PULSE_SIMPLE=\"$P\"} ${GENG_CFLAGS:-}"
GENG_LDFLAGS="$HL ${GENG_LDFLAGS:-}"
PKG_CONFIG_PATH=$I${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}
PKG_CONFIG_PATH_FOR_TARGET=$I${PKG_CONFIG_PATH_FOR_TARGET:+:$PKG_CONFIG_PATH_FOR_TARGET}
export GENG_PKG_CONFIG GENG_CFLAGS GENG_LDFLAGS PKG_CONFIG_PATH PKG_CONFIG_PATH_FOR_TARGET
geng make Main --output=../puritty "$@"
