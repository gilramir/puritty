#!/bin/sh
# Builds the ssh tests' client for Java (docs/android.md AN13), ssh-tests.jar,
# and ssh-crypto's tests, crypto-tests.jar, with geng-lang's compiler.
set -e
cd "$(dirname "$0")"
R=${GENG_LANG:-/home/gram/prj/geng-lang}
export GENG_STD=$R/std PATH=$R/.devbox/nix/profile/default/bin:$PATH
$R/compiler/app make Main --output=ssh-tests.jar "$@"
cd ../../../ssh-crypto/tests/jvm
exec $R/compiler/app make Main --output=crypto-tests.jar "$@"
