# Sourced by puritty's build scripts, after they set PURITTY to the
# repository's root: which Geng builds puritty, and how to run it.
#
# The compiler:
# 1. GENG_LANG, when it is set: that geng-lang checkout's, built
#    (`devbox run build` in its compiler/), for working on Geng and puritty
#    together.
# 2. Otherwise an installed release: the one in GENG_RELEASE (its folder,
#    /opt/geng-0.1.1 when not set), or else the `geng` on PATH, Geng 0.1.0
#    or later.
# 3. Otherwise ../geng-lang beside this repository, when its compiler is
#    built.
#
# The tools around it, node and clang (and the Windows cross toolchain),
# come from the same checkout, or from ../geng-lang when there is one, whose
# devbox pins them; with neither, from PATH: Node.js 22 or later, and the C
# compiler Geng picks (GENG_CC, or else the first of clang, gcc and cc).
#
# Afterwards `geng ARGS` runs the compiler, GENG_TOOLS is the checkout the
# tools come from, and GENG_CHECKOUT_CC its clang, each empty without one;
# GENG_RELEASE is the installed release's folder, empty when a checkout's
# compiler is used.
GENG_TOOLS=${GENG_LANG:-}
if [ -z "$GENG_TOOLS" ] && [ -x "$PURITTY/../geng-lang/.devbox/nix/profile/default/bin/node" ]; then
    GENG_TOOLS=$(cd "$PURITTY/../geng-lang" && pwd)
fi
GENG_CHECKOUT_CC=
if [ -n "$GENG_TOOLS" ]; then
    PATH=$GENG_TOOLS/.devbox/nix/profile/default/bin:$PATH
    GENG_CHECKOUT_CC=$GENG_TOOLS/.devbox/nix/profile/default/bin/clang
    export PATH
fi

GENG_RELEASE=${GENG_RELEASE:-/opt/geng-0.1.1}
if [ -n "${GENG_LANG:-}" ]; then
    [ -x "$GENG_LANG/compiler/app" ] || {
        echo "puritty: GENG_LANG is $GENG_LANG, whose compiler is not built: run \`devbox run build\` in its compiler/" >&2
        exit 1
    }
    GENG_FROM=$GENG_LANG
elif [ -x "$GENG_RELEASE/bin/geng" ]; then
    GENG_FROM=
    geng() { "$GENG_RELEASE/bin/geng" "$@"; }
elif command -v geng >/dev/null; then
    GENG_FROM=
    GENG_RELEASE=$(dirname "$(dirname "$(readlink -f "$(command -v geng)")")")
elif [ -n "$GENG_TOOLS" ] && [ -x "$GENG_TOOLS/compiler/app" ]; then
    GENG_FROM=$GENG_TOOLS
else
    echo "puritty: no Geng: install Geng 0.1.0 or later (https://geng-lang.org) and put its bin/ on PATH or its folder in GENG_RELEASE, or set GENG_LANG to a geng-lang checkout" >&2
    exit 1
fi
if [ -n "$GENG_FROM" ]; then
    # the backend, which only a checkout from before the compiler was one
    # native program has, and only its app reads
    GENG_BIN=$GENG_FROM/compiler/geng
    GENG_STD=$GENG_FROM/std
    GENG_RELEASE=
    export GENG_BIN GENG_STD
    geng() { "$GENG_FROM/compiler/app" "$@"; }
else
    # a release finds its own backend and standard library
    unset GENG_BIN GENG_STD
    export GENG_RELEASE
    command -v node >/dev/null || {
        echo "puritty: Geng runs on Node.js 22 or later, and there is no node on PATH" >&2
        exit 1
    }
fi
