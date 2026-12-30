#!/bin/sh
# Copies the part of Bouncy Castle that ssh-crypto compiles for Java
# (docs/android.md AN13) from its source JAR into
# src/Ext/org/puritty/crypto/bc/: X25519 and Ed25519 and the arithmetic
# under them. Nothing is changed but the package's name, so that an app may
# have another Bouncy Castle beside it. SHA512Digest there is ssh-crypto's
# own, over Java's, since Bouncy Castle's brings 230 more files with it.
#
# usage: packages/ssh-crypto/vendor-bc.sh [SOURCES_JAR]
#   (default: fetched from Maven Central, and held to the hash below)
set -e
version=1.87
sha256=80f01e81d834fef90f50d1c63d5f5cb9b0fc9d5a71b6e8b105e47c88349a15db
here=$(cd "$(dirname "$0")" && pwd)
to=$here/src/Ext/org/puritty/crypto/bc
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
jar=${1:-$work/sources.jar}
[ -n "$1" ] || curl -sSfo "$jar" "https://repo1.maven.org/maven2/org/bouncycastle/bcprov-jdk18on/$version/bcprov-jdk18on-$version-sources.jar"
echo "$sha256  $jar" | sha256sum -c --quiet
mkdir "$work/src"
unzip -qo "$jar" -d "$work/src"
for f in math/ec/rfc7748/X25519 math/ec/rfc7748/X25519Field \
  math/ec/rfc8032/Codec math/ec/rfc8032/Ed25519 math/ec/rfc8032/Scalar25519 math/ec/rfc8032/ScalarUtil math/ec/rfc8032/Wnaf \
  math/raw/Bits math/raw/Interleave math/raw/Mod math/raw/Nat math/raw/Nat256 crypto/Digest util/Arrays util/Integers util/Objects util/Pack; do
  mkdir -p "$to/$(dirname $f)"
  sed 's/org\.bouncycastle/org.puritty.crypto.bc/g' "$work/src/org/bouncycastle/$f.java" > "$to/$f.java"
done
cp "$work/src/META-INF/LICENSE.md" "$to/LICENSE.md"
echo "$version" > "$to/VERSION"
echo "copied Bouncy Castle $version into $to"
