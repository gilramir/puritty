#!/bin/sh
# Puts puritty in the desktop's menu for this user: three entries, puritty
# (a terminal on this computer), puritty ssh (the list of your hosts) and
# puritty SFTP (a host's files), with their icons. They start the puritty
# beside this script, where it is now: run this again after moving the
# folder. Nothing needs root; the files go to ~/.local/share/applications
# and ~/.local/share/icons/hicolor ($XDG_DATA_HOME, when it is set).
#
#   ./install-desktop.sh             add them
#   ./install-desktop.sh --remove    take them away
#
# In a checkout of puritty's source, app/linux/install-desktop.sh does the
# same for app/puritty.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
sizes="16x16 24x24 32x32 48x48 64x64 256x256"
names="puritty puritty-ssh puritty-sftp"

refresh() {
    # a menu that keeps a cache is told; one that has none reads the files
    touch "$data/icons/hicolor" 2>/dev/null || true
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$data/applications" 2>/dev/null || true
    fi
}

case "${1:-}" in
"") ;;
--remove)
    for n in $names; do
        rm -f "$data/applications/$n.desktop" "$data/icons/hicolor/scalable/apps/$n.svg"
        for s in $sizes; do rm -f "$data/icons/hicolor/$s/apps/$n.png"; done
    done
    refresh
    echo "puritty's menu entries and icons are removed from $data"
    exit 0
    ;;
*)
    echo "usage: $0 [--remove]" >&2
    exit 2
    ;;
esac

if [ -d "$here/share/applications" ]; then
    app=$here/puritty
    share=$here/share
else
    app=$(cd "$here/.." && pwd)/puritty
    share=$(mktemp -d)
    trap 'rm -rf "$share"' EXIT
    "$here/stage-desktop.sh" "$share"
fi
[ -x "$app" ] || { echo "install-desktop: there is no $app" >&2; exit 1; }
# characters a desktop entry's Exec, or the sed below, reads as its own
case $app in
*[\"\\\`\$%\&\|]*)
    echo "install-desktop: $app has a character that a menu entry cannot hold: move the folder to a plainer path" >&2
    exit 1
    ;;
esac
mkdir -p "$data/applications"
for n in $names; do
    for s in $sizes; do
        mkdir -p "$data/icons/hicolor/$s/apps"
        cp "$share/icons/hicolor/$s/apps/$n.png" "$data/icons/hicolor/$s/apps/$n.png"
    done
    mkdir -p "$data/icons/hicolor/scalable/apps"
    cp "$share/icons/hicolor/scalable/apps/$n.svg" "$data/icons/hicolor/scalable/apps/$n.svg"
    # quoted, for a folder with a space in its name
    sed "s|^Exec=puritty|Exec=\"$app\"|" "$share/applications/$n.desktop" >"$data/applications/$n.desktop"
done
refresh
echo "puritty, puritty ssh and puritty SFTP are in the menu: they start $app"
echo "To take them away: $0 --remove"
