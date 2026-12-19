#!/bin/sh
# The application's unit tests (docs/settings.md ST17), built with the passes the
# core is built with, on node, with `test`. Its
# arguments are the runner's, e.g. a glob of the tests to run. The Geng is
# scripts/geng-toolchain.sh's.
set -e
cd "$(dirname "$0")"
PURITTY=$(cd ../.. && pwd)
. "$PURITTY/scripts/geng-toolchain.sh"
GENG_CORE_PASSES=specialize,foldspec,transient,arraypop,mono,inline,float,floatin,mutual,case,tailcall,inplace,drop,appends
export GENG_CORE_PASSES
geng make Tests --output=app >/dev/null
exec node app "$@"
