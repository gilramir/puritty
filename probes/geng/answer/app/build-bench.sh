#!/bin/sh
# Builds Bench.geng, what a post costs, with devbox's clang (geng-lang's).
set -e
cd "$(dirname "$0")"
R=${GENG_LANG:-/home/gram/prj/geng-lang}
C=$R/vendor/gren-lang/compiler
PATH=$R/.devbox/nix/profile/default/bin:$PATH \
GENG_BIN=$C/geng GENG_STD=$R/std GENG_CC=$R/.devbox/nix/profile/default/bin/clang NIX_HARDENING_ENABLE= \
GENG_CORE_PASSES=specialize,foldspec,transient,arraypop,mono,inline,float,floatin,mutual,case,tailcall \
  exec node $C/app make Bench --output=bench "$@"
