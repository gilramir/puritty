#!/usr/bin/env python3
"""The site's picture of the file tab (docs/sftp.md FT55): the working
model's pretend computer and host (`--try-file-view`, nothing real in it),
the holiday pictures selected and being copied to the host. The computer is
called `laptop` by a UTS namespace of its own, since the file tab says this
machine's name; the tab is renamed `web1`, as an ssh tab to it would be.

    devbox run -- python3 docs/images/file-view.py     (after app/build.sh)

Writes docs/images/file-view.png.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402  (its xdotool)
import pixels  # noqa: E402  (its fonts)
from PIL import Image  # noqa: E402

OUT = Path(__file__).resolve().parent / "file-view.png"
WORK = ROOT / ".harness-work" / "file-view-picture"
DISPLAY = ":83"


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "me").mkdir(parents=True)
    shot = WORK / "shot.ppm"
    config = WORK / "config.toml"
    config.write_text('[window]\ncolumns = 104\nrows = 31\n\n[font]\nfamily = "Fira Code"\nsize = 12\n\n[colors]\nscheme = "ghostty"\n')
    xdo = hosts.xdotool()
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96",
               LANG="C.UTF-8", HOME=str(WORK / "me"), XDG_CONFIG_HOME=str(WORK / "me"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    env.pop("LC_ALL", None)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    def press(*ks):
        subprocess.run([xdo, "key", "--delay", "60", *ks], env=env)
        time.sleep(0.5)

    app = subprocess.Popen(["unshare", "-r", "-u", "sh", "-c", 'hostname laptop; exec "$0" --config "$1" --try-file-view', str(ROOT / "app/puritty"), str(config)],
                           env=env, stdout=subprocess.DEVNULL, stderr=open(WORK / "err.txt", "w"))
    try:
        time.sleep(3)
        wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([xdo, "windowfocus", "--sync", wid], env=env)
        press("ctrl+shift+r")
        subprocess.run([xdo, "type", "web1"], env=env)
        press("Return")
        # the pointer away from the rows
        subprocess.run([xdo, "mousemove", "1390", "890"], env=env)
        # the host's side in img/, this computer's in Pictures/holiday
        press("Down", "Down", "Down", "Down", "Return")
        press("Tab")
        press("Down", "Down", "Down", "Down", "Down", "Return")
        press("Down", "Down", "Return")
        time.sleep(1)
        # ten pictures, copied, the picture taken on the way
        press("Down", "Down", "Down", *["shift+Down"] * 9)
        press("F5", "Return")
        time.sleep(1.2)
        Image.open(shot).convert("RGB").save(OUT, optimize=True)
    finally:
        app.terminate()
        app.wait()
        xvfb.terminate()
        xvfb.wait()
    print(OUT, Image.open(OUT).size)


if __name__ == "__main__":
    main()
