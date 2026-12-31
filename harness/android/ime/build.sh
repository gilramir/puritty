#!/usr/bin/env bash
# The test's Korean input method, .harness-work/android/puritty-ime.apk (docs/android.md AN19).
# JAVA_HOME is a JDK 21 or javac is on PATH; ANDROID_HOME is the SDK, ~/Android/Sdk when unset.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd); out=$root/.harness-work/android; work=$out/ime; keys=$out/debug.p12
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}; tools=$(ls -d "$sdk"/build-tools/* | sort -V | tail -1); jar=$sdk/platforms/android-36/android.jar
export PATH=${JAVA_HOME:+$JAVA_HOME/bin:}$PATH
rm -rf "$work"; mkdir -p "$work"/{classes,dex}
javac --release 21 -Xlint:all,-options,-deprecation -cp "$jar" -d "$work/classes" "$here"/org/puritty/ime/*.java
"$tools/d8" --release --min-api 26 --lib "$jar" --output "$work/dex" "$work"/classes/org/puritty/ime/*.class
"$tools/aapt2" compile --dir "$here/res" -o "$work/res.zip"
"$tools/aapt2" link -I "$jar" --manifest "$here/AndroidManifest.xml" -o "$work/unsigned.apk" "$work/res.zip"
(cd "$work/dex" && zip -q ../unsigned.apk classes*.dex)
"$tools/zipalign" -f 4 "$work/unsigned.apk" "$work/aligned.apk"
[ -f "$keys" ] || keytool -genkeypair -keystore "$keys" -storetype PKCS12 -storepass geng-debug -alias debug -keyalg EC -dname CN=debug -validity 9999
"$tools/apksigner" sign --ks "$keys" --ks-pass pass:geng-debug --out "$out/puritty-ime.apk" "$work/aligned.apk"
rm -rf "$work" "$out/puritty-ime.apk.idsig"; ls -l "$out/puritty-ime.apk"
