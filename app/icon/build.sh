#!/bin/sh
# Renders the icons' SVGs to PNGs, puritty's own and the ssh and SFTP
# launchers' (docs/windows.md WS42), packs each one's .ico and writes
# packages/x11's puritty_icon.h (the X windows'). The PNGs, the .icos and
# the header are committed, so a build needs none of this; run it after
# changing an SVG. Chromium comes from geng-lang's browser harness.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
R=${GENG_LANG:-/home/gram/prj/geng-lang}
mkdir -p "$here/png/ssh" "$here/png/sftp"
(cd "$R/harness/browser-runner" && PATH="$R/.devbox/nix/profile/default/bin:$PATH" node "$here/render.cjs" "$here")
python3 "$here/pack-ico.py"
python3 "$here/pack-x11.py"
