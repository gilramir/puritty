#!/usr/bin/env bash
# The timing app, .harness-work/android/puritty-timing.apk (docs/android.md AN12).
#
#   harness/android/build.sh             build it
#   harness/android/build.sh desktop     and run the same on this machine's Java
#
# GENG is the compiler with the JVM backend, JAVA_HOME a JDK 21, and
# ANDROID_HOME the SDK, ~/Android/Sdk when unset. The inputs are
# harness/perf.py's, 4 MB of each, and each screen is held to native
# core-bench's (BENCH), so both have to have been made.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd)
: "${GENG:?the geng that has the JVM backend}" "${JAVA_HOME:?a JDK 21}"
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}; tools=$(ls -d "$sdk"/build-tools/* | sort -V | tail -1); jar=$sdk/platforms/android-36/android.jar
inputs=$root/.harness-work/perf/inputs; bench=${BENCH:-$root/harness/bench/core-bench}
work=$root/.harness-work/android; keys=$work/debug.p12
mkdir -p "$work"; rm -rf "$work"/{classes,desktop,dex,assets,core.jar,*.apk}; mkdir -p "$work"/{classes,desktop,dex,assets}

(cd "$here" && "$GENG" make Core --output="$work/core.jar")
for f in "$inputs"/*.txt; do
  name=$(basename "$f" .txt); head -c 4000000 "$f" > "$work/assets/$name"
  echo "$name $("$bench" "$work/assets/$name" dump | sed 's/.*dump //')"
done > "$work/names"; mv "$work/names" "$work/assets/names"

shell=$here/shell/org/puritty/timing
"$JAVA_HOME/bin/javac" --release 21 -cp "$work/core.jar" -d "$work/desktop" "$shell"/{Runs,Desktop}.java
"$JAVA_HOME/bin/javac" --release 21 -cp "$work/core.jar:$jar" -d "$work/classes" "$shell"/{Runs,Timing}.java
PATH=$JAVA_HOME/bin:$PATH "$tools/d8" --release --min-api 26 --lib "$jar" --output "$work/dex" "$work/core.jar" "$work"/classes/org/puritty/timing/*.class
"$tools/aapt2" link -I "$jar" --manifest "$here/shell/AndroidManifest.xml" -A "$work/assets" -o "$work/unsigned.apk"
(cd "$work/dex" && zip -q ../unsigned.apk classes*.dex)
"$tools/zipalign" -f 4 "$work/unsigned.apk" "$work/aligned.apk"
# A key of this machine's own, for installing by adb and never for Google Play.
[ -f "$keys" ] || "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$keys" -storetype PKCS12 -storepass geng-debug -alias debug -keyalg EC -dname CN=debug -validity 9999
PATH=$JAVA_HOME/bin:$PATH "$tools/apksigner" sign --ks "$keys" --ks-pass pass:geng-debug --out "$work/puritty-timing.apk" "$work/aligned.apk"
PATH=$JAVA_HOME/bin:$PATH "$tools/apksigner" verify "$work/puritty-timing.apk"
rm "$work"/{unsigned,aligned}.apk; ls -l "$work/puritty-timing.apk"
[ "${1:-}" != desktop ] || "$JAVA_HOME/bin/java" -cp "$work/core.jar:$work/desktop" org.puritty.timing.Desktop "$work/assets"
