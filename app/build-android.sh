#!/usr/bin/env bash
# puritty for Android, app/puritty.apk (docs/android.md AN14): app/android's
# program over app/src as a JAR, the shell around it, and the APK, with the
# SDK's own tools and no Gradle.
#
#   GENG_LANG=~/prj/geng-lang app/build-android.sh
#
# ANDROID_HOME is the SDK, ~/Android/Sdk when unset. The key is this machine's
# own, for installing by adb or by hand, and never for Google Play.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd); here=$root/app/android; work=$root/.harness-work/android/app
R=${GENG_LANG:?a geng-lang checkout, whose compiler has the JVM backend}
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}; tools=$(ls -d "$sdk"/build-tools/* | sort -V | tail -1); jar=$sdk/platforms/android-36/android.jar
export GENG_STD=$R/std PATH=$R/.devbox/nix/profile/default/bin:$PATH
keys=$root/.harness-work/android/debug.p12
rm -rf "$work"; mkdir -p "$work"/{classes,dex}
version=$(sed -n '/^purittyVersion =/{n;s/.*"\(.*\)".*/\1/p}' "$root/app/src/Start.geng")
if [ "${1:-}" != shell ]; then (cd "$here" && "$R/compiler/app" make Main --output="$root/.harness-work/android/puritty.jar"); fi
jars=$root/.harness-work/android/puritty.jar
# ICON is two_terminals, the desktop's ssh icon, or one_terminal, puritty's own.
sed "s/@mipmap\/ICON/@mipmap\/${ICON:-two_terminals}/" "$here/shell/AndroidManifest.xml" > "$work/AndroidManifest.xml"
"$tools/aapt2" compile --dir "$here/shell/res" -o "$work/res.zip"
# TRACE=1 for one that writes what Android told it, docs/android.md AN26; TRACE=keys for what is typed too, a tester's own wish only.
case "${TRACE:-}" in "") trace= ;; keys) trace=-trace-keys ;; *) trace=-trace ;; esac
# DEBUG=1 for an app adb may look inside of (run-as)
"$tools/aapt2" link ${DEBUG:+--debug-mode} -I "$jar" --manifest "$work/AndroidManifest.xml" --java "$work/java" --version-name "$version$trace" --version-code "$(date +%y%m%d%H)" -o "$work/unsigned.apk" "$work/res.zip"
javac --release 21 -Xlint:all,-options -cp "$jars:$jar" -d "$work/classes" "$here"/shell/org/puritty/app/*.java "$work"/java/org/puritty/app/R.java
# Android's class path is given to D8 apart, or it says each missing class.
"$tools/d8" --release --min-api 26 --lib "$jar" --output "$work/dex" "$jars" "$work"/classes/org/puritty/app/*.class
(cd "$work/dex" && zip -q ../unsigned.apk classes*.dex)
"$tools/zipalign" -f 4 "$work/unsigned.apk" "$work/aligned.apk"
[ -f "$keys" ] || keytool -genkeypair -keystore "$keys" -storetype PKCS12 -storepass geng-debug -alias debug -keyalg EC -dname CN=debug -validity 9999
"$tools/apksigner" sign --ks "$keys" --ks-pass pass:geng-debug --out "$root/app/puritty.apk" "$work/aligned.apk"
"$tools/apksigner" verify "$root/app/puritty.apk"
rm -f "$root/app/puritty.apk.idsig"; ls -l "$root/app/puritty.apk"
