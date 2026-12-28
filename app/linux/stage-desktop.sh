#!/bin/sh
# Puts puritty's desktop entries (the terminal, ssh and SFTP) and their
# icons under a share folder, as /usr/share has them: the .deb's, and the
# share/ of a .tar.gz, which install-desktop.sh installs from
# (docs/windows.md WS42).
#
#   app/linux/stage-desktop.sh SHARE
set -e
share=${1:?usage: app/linux/stage-desktop.sh SHARE}
here="$(cd "$(dirname "$0")" && pwd)"
icons=$here/../icon
mkdir -p "$share/applications" "$share/icons/hicolor/scalable/apps"
for n in puritty puritty-ssh puritty-sftp; do
    case $n in
    puritty) png=$icons/png ;;
    *) png=$icons/png/${n#puritty-} ;;
    esac
    for s in 16 24 32 48 64 256; do
        mkdir -p "$share/icons/hicolor/${s}x${s}/apps"
        cp "$png/$s.png" "$share/icons/hicolor/${s}x${s}/apps/$n.png"
    done
    cp "$icons/$n.svg" "$share/icons/hicolor/scalable/apps/$n.svg"
    cp "$here/$n.desktop" "$share/applications/$n.desktop"
done
