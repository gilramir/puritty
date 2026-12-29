#!/bin/sh
# Builds puritty's MSI (docs/windows.md WS39) from a folder holding what the
# zip holds: puritty.exe, LICENSE, THIRD-PARTY-NOTICES.md and LICENSES/ (a
# README.txt and the zip's install-shortcuts there are left out). WiX v7 builds it on the signing machine,
# beelink1, which has it (C:\Program Files\WiX Toolset v7.0, with the UI and
# Util extensions added globally); the MSI comes back to OUT. Signing it is
# scripts/sign-windows.sh's, after; the exe in it is signed before, when it
# is to be.
#
#   scripts/msi-windows.sh STAGE VERSION OUT.msi
#   scripts/msi-windows.sh dist/0.4.0/stage/puritty-0.4.0-windows-x64 0.4.0 dist/0.4.0/puritty-0.4.0-windows-x64.msi
#
# VERSION is the MSI's, three numbers (Windows compares the first three).
# PURITTY_SIGN_HOST (beelink1) names another machine.
set -e
stage=${1:?usage: scripts/msi-windows.sh STAGE VERSION OUT.msi}
version=${2:?usage: scripts/msi-windows.sh STAGE VERSION OUT.msi}
out=${3:?usage: scripts/msi-windows.sh STAGE VERSION OUT.msi}
case $version in
[0-9]*.[0-9]*.[0-9]*) ;;
*) echo "msi-windows: the version is three numbers, not $version" >&2; exit 1 ;;
esac
for f in puritty.exe LICENSE THIRD-PARTY-NOTICES.md LICENSES; do
    [ -e "$stage/$f" ] || { echo "msi-windows: no $stage/$f" >&2; exit 1; }
done
root=$(cd "$(dirname "$0")/.." && pwd)
host=${PURITTY_SIGN_HOST:-beelink1}
wix='C:\Program Files\WiX Toolset v7.0\bin\wix.exe'
dir=puritty-msi-$$
work=$(mktemp -d)
trap 'rm -rf "$work"; ssh "$host" "Remove-Item -Recurse -Force $dir -ErrorAction SilentlyContinue" >/dev/null 2>&1 || true' EXIT

mkdir -p "$work/src/stage"
cp "$stage/puritty.exe" "$stage/LICENSE" "$stage/THIRD-PARTY-NOTICES.md" "$work/src/stage/"
cp -r "$stage/LICENSES" "$work/src/stage/LICENSES"
cp "$root/app/windows/msi/puritty.wxs" "$root/app/windows/msi/banner.jpg" "$root/app/windows/msi/dialog.jpg" \
   "$root/app/icon/puritty.ico" "$root/app/icon/puritty-ssh.ico" "$root/app/icon/puritty-sftp.ico" "$work/src/"
# the license screen's text: LICENSE as RTF, one paragraph a line
python3 - "$stage/LICENSE" "$work/src/stage/License.rtf" <<'EOF'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
def esc(line):
    out = []
    for ch in line:
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ord(ch) > 127:
            out.append("\\u%d?" % (ord(ch) if ord(ch) < 32768 else ord(ch) - 65536))
        else:
            out.append(ch)
    return "".join(out)
body = "\\par\n".join(esc(l) for l in text.rstrip("\n").split("\n"))
open(sys.argv[2], "w", encoding="ascii").write(
    "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0\\fnil Tahoma;}}\\f0\\fs16\n" + body + "\\par\n}\n")
EOF

echo "== building the MSI $version on $host"
tar -C "$work/src" -cf "$work/src.tar" .
ssh "$host" "New-Item -ItemType Directory -Force $dir | Out-Null"
scp -q "$work/src.tar" "$host:$dir/src.tar"
# the login shell there is PowerShell 5: `;` between commands, `&` to run a
# quoted path, $LASTEXITCODE for a program's failure
ssh "$host" "Set-Location $dir; tar -xf src.tar; if (\$LASTEXITCODE -ne 0) { exit 1 }; & '$wix' build -nologo -arch x64 -ext WixToolset.UI.wixext -ext WixToolset.Util.wixext -d Version=$version -bindpath stage=stage -o puritty.msi puritty.wxs; if (\$LASTEXITCODE -ne 0) { exit 1 }" || {
    echo "msi-windows: wix build failed on $host" >&2
    exit 1
}
# Windows Installer's own checks (ICE): an error fails the build. ICE57 is
# skipped: it takes the Start menu for per-user data, which in a package
# for either scope it is not (puritty.wxs, StartMenu). The warnings meant:
# ICE61, any version replacing the one there (AllowDowngrades, as Go's MSI
# has it); ICE69, the shortcut naming the exe of another component
ssh "$host" "Set-Location $dir; & '$wix' msi validate -nologo -sice ICE57 puritty.msi; if (\$LASTEXITCODE -ne 0) { exit 1 }" || {
    echo "msi-windows: the MSI fails Windows Installer's checks (ICE)" >&2
    exit 1
}
scp -q "$host:$dir/puritty.msi" "$out"
chmod 644 "$out"
echo "== built: $out"
