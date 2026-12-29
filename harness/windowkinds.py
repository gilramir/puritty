#!/usr/bin/env python3
"""Each kind of window its own class and icon (docs/windows.md WS44).

puritty is started on Xvfb each way a launcher or a user starts it, and its
window's `WM_CLASS` and `_NET_WM_ICON` read back with Xlib. The class must
be the one the kind's desktop entry in app/linux names in `StartupWMClass`,
and the icon, pixel for pixel, the PNGs of app/icon/png.

usage (from puritty's devbox, after app/build.sh):
    harness/windowkinds.py [PURITTY]
"""
import ctypes
import getpass
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

from screens import APP, ROOT, start_xvfb, xlib

SIZES = [16, 24, 32, 48, 64]
CASES = [
    ("puritty", []),
    ("puritty", ["terminal"]),
    ("puritty", ["settings"]),
    ("puritty-ssh", ["hosts"]),
    ("puritty-ssh", ["ssh", "nobody@127.0.0.1"]),
    ("puritty-ssh", ["--host", "here"]),
    ("puritty-sftp", ["sftp"]),
    ("puritty-sftp", ["sftp", "nobody@127.0.0.1"]),
]


def windows(display):
    """Each top-level window with a WM_CLASS: the class's bytes, the icon's values."""
    x = xlib()
    d = x.XOpenDisplay(display.encode())
    if not d:
        raise RuntimeError(f"cannot open {display}")

    def prop(w, name):
        kind, fmt = ctypes.c_ulong(), ctypes.c_int()
        items, after = ctypes.c_ulong(), ctypes.c_ulong()
        data = ctypes.c_void_p()
        x.XGetWindowProperty(d, w, x.XInternAtom(d, name, 0), 0, 1 << 20, 0, 0, ctypes.byref(kind), ctypes.byref(fmt),
                             ctypes.byref(items), ctypes.byref(after), ctypes.byref(data))
        if not data.value:
            return None
        if fmt.value == 32:  # Xlib gives each 32-bit value as a long
            got = [v & 0xFFFFFFFF for v in (ctypes.c_ulong * items.value).from_address(data.value)]
        else:
            got = ctypes.string_at(data.value, items.value)
        x.XFree(data)
        return got

    root, parent, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_uint()
    children = ctypes.POINTER(ctypes.c_ulong)()
    x.XQueryTree(d, x.XRootWindow(d, 0), ctypes.byref(root), ctypes.byref(parent), ctypes.byref(children), ctypes.byref(n))
    found = []
    for i in range(n.value):
        cls = prop(children[i], b"WM_CLASS")
        if cls:
            found.append((cls, prop(children[i], b"_NET_WM_ICON")))
    x.XCloseDisplay(d)
    return found


def pictures(entry):
    folder = ROOT / "app" / "icon" / "png" / entry.removeprefix("puritty").removeprefix("-")
    values = []
    for size in SIZES:
        px = Image.open(folder / f"{size}.png").convert("RGBA").tobytes()
        values += [size, size]
        values += [px[i + 3] << 24 | px[i] << 16 | px[i + 1] << 8 | px[i + 2] for i in range(0, len(px), 4)]
    return values


def main():
    app = Path(sys.argv[1]) if len(sys.argv) > 1 else APP
    wrong = []
    for entry, args in CASES:
        desktop = (ROOT / "app" / "linux" / f"{entry}.desktop").read_text()
        name = re.search(r"^StartupWMClass=(.*)$", desktop, re.M).group(1)
        want = f"{entry}\0{name}\0".encode()
        # a display and a home of its own each: nothing outside is read or written
        xvfb, display = start_xvfb()
        home = Path(tempfile.mkdtemp(prefix="windowkinds-"))
        (home / "config" / "puritty").mkdir(parents=True)
        (home / "config" / "puritty" / "config.toml").write_text(
            '[hosts.here]\nhost = "127.0.0.1"\nuser = "nobody"\n')
        env = dict(os.environ, DISPLAY=display, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
                   XDG_STATE_HOME=str(home / "state"), XDG_DATA_HOME=str(home / "data"), SHELL="/bin/sh",
                   USER=getpass.getuser(), PURITTY_NO_XIM="1")
        env.pop("SSH_AUTH_SOCK", None)
        p, got = None, []
        try:
            p = subprocess.Popen([str(app), *args], env=env, stdout=subprocess.DEVNULL,
                                 stderr=open(home / "stderr.txt", "w"))
            for _ in range(60):
                time.sleep(0.1)
                got = [w for w in windows(display) if w[0].lower().startswith(b"puritty") and w[1]]
                if got:
                    break
        finally:
            if p:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
            xvfb.kill()
            xvfb.wait()
        said = " ".join(["puritty", *args])
        if len(got) != 1:
            wrong.append(f"{said}: {len(got)} windows ({(home / 'stderr.txt').read_text().strip()[:200]})")
        else:
            if got[0][0] != want:
                wrong.append(f"{said}: WM_CLASS {got[0][0]!r}, want {want!r}")
            if got[0][1] != pictures(entry):
                wrong.append(f"{said}: the icon is not {entry}'s")
        print(f"{said}: {got[0][0] if got else None!r}")
        shutil.rmtree(home)
    if wrong:
        sys.exit("windowkinds.py: " + "; ".join(wrong))
    print(f"windowkinds.py: {len(CASES)} windows, each its own class and icon")


if __name__ == "__main__":
    main()
