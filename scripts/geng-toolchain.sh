# Sourced by puritty's build scripts, after they set PURITTY to the
# repository's root: which Geng builds puritty, and how to run it.
#
# 1. GENG_LANG, when it is set: that geng-lang checkout, its compiler built
#    (`devbox run build` in its compiler/), with its devbox's node and clang.
# 2. Otherwise ../geng-lang beside this repository, when its compiler is
#    built: the same, found without being named.
# 3. Otherwise the `geng` on PATH: an installed release, Geng 0.1.0 or
#    later, which finds its own standard library, with the C compiler it
#    picks (GENG_CC, or else the first of clang, gcc and cc on PATH).
#
# Afterwards `geng ARGS` runs the compiler, and GENG_CHECKOUT_CC is the
# checkout's clang, or empty for an installed release.
if [ -z "${GENG_LANG:-}" ] && [ -x "$PURITTY/../geng-lang/compiler/geng" ]; then
    GENG_LANG=$(cd "$PURITTY/../geng-lang" && pwd)
fi
if [ -n "${GENG_LANG:-}" ]; then
    [ -x "$GENG_LANG/compiler/geng" ] || {
        echo "puritty: GENG_LANG is $GENG_LANG, whose compiler is not built: run \`devbox run build\` in its compiler/" >&2
        exit 1
    }
    PATH=$GENG_LANG/.devbox/nix/profile/default/bin:$PATH
    GENG_BIN=$GENG_LANG/compiler/geng
    GENG_STD=$GENG_LANG/std
    GENG_CHECKOUT_CC=$GENG_LANG/.devbox/nix/profile/default/bin/clang
    export PATH GENG_LANG GENG_BIN GENG_STD
    geng() { node "$GENG_LANG/compiler/app" "$@"; }
else
    command -v geng >/dev/null || {
        echo "puritty: no Geng: install Geng 0.1.0 or later (https://geng-lang.org) and put its bin/ on PATH, or set GENG_LANG to a geng-lang checkout" >&2
        exit 1
    }
    command -v node >/dev/null || {
        echo "puritty: Geng runs on Node.js 22 or later, and there is no node on PATH" >&2
        exit 1
    }
    GENG_CHECKOUT_CC=
fi
