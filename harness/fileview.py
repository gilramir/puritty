#!/usr/bin/env python3
"""The file tab's working model (docs/sftp.md FT55), puritty --try-file-view
on Xvfb driven with xdotool: the two panes opened, a selection, a copy by
F5 into the other side through its box, the conflict question, a drag from
one pane to the other, a rename, a delete, the places' drop-down, and
Ctrl+Shift+E to the terminal and back. Each step's picture is written to
.harness-work/fileview/ to look at.

    harness/fileview.py                  (from puritty's devbox, after app/build.sh)
    harness/fileview.py ko_KR.UTF-8      in Korean, as the system speaks
    harness/fileview.py ko_KR.UTF-8 en   in English all the same
"""
import os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixels
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".harness-work" / "fileview"; OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.png"):
    old.unlink()
DISPLAY = ":78"
xdo = subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"], capture_output=True, text=True, check=True).stdout.split()
xdo = [l for l in xdo if not l.endswith("-man")][0] + "/bin/xdotool"
lang = sys.argv[1] if len(sys.argv) > 1 else "C.UTF-8"
# a second argument is the settings' [window] language, over LANG's (FT56)
speaks = f'language = "{sys.argv[2]}"\n' if len(sys.argv) > 2 else ""
env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG=lang)
env.pop("LC_ALL", None)
home = OUT / "home"; shutil.rmtree(home, ignore_errors=True); (home / "config" / "puritty").mkdir(parents=True)
shot = home / "shot.ppm"
(home / "config" / "puritty" / "config.toml").write_text("[window]\ncolumns = 150\nrows = 42\n" + speaks)
env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
def keys(*ks): subprocess.run([xdo, "key", "--delay", "80"] + list(ks), env=env); time.sleep(0.5)
def typ(t): subprocess.run([xdo, "type", "--delay", "30", t], env=env); time.sleep(0.5)
def save(name, wait=0.4):
    time.sleep(wait)
    for _ in range(10):
        try:
            Image.open(shot).save(OUT / f"{name}.png"); print("shot", name); return
        except OSError:
            time.sleep(0.2)
    raise SystemExit(f"no picture for {name}")
def window():
    out = subprocess.run([xdo, "getwindowgeometry", wid], env=env, capture_output=True, text=True).stdout
    return out
def drag(x0, y0, x1, y1, shift=False):
    subprocess.run([xdo, "mousemove", "--window", wid, str(x0), str(y0)], env=env); time.sleep(0.2)
    if shift: subprocess.run([xdo, "keydown", "shift"], env=env)
    subprocess.run([xdo, "mousedown", "1"], env=env); time.sleep(0.2)
    for i in range(1, 9):
        subprocess.run([xdo, "mousemove", "--window", wid, str(x0 + (x1 - x0) * i // 8), str(y0 + (y1 - y0) * i // 8)], env=env); time.sleep(0.08)
    time.sleep(0.3)
    save("drag-over")
    subprocess.run([xdo, "mouseup", "1"], env=env)
    if shift: subprocess.run([xdo, "keyup", "shift"], env=env)
    time.sleep(0.4)
p = subprocess.Popen([str(ROOT / "app/puritty"), "--try-file-view"], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
try:
    time.sleep(3)
    wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True).stdout.split()[0]
    subprocess.run([xdo, "windowfocus", "--sync", wid], env=env); time.sleep(0.5)
    print(window())
    save("00-open", 1.0)
    # the local side: into Pictures/holiday, three selected
    keys("Tab"); save("01-local-active")
    keys("Down", "Down", "Down", "Down", "Down", "Return"); save("02-pictures", 0.6)
    keys("Down", "Down", "Return"); save("03-holiday", 0.6)
    keys("Down", "space", "space", "shift+Down", "shift+Down"); save("04-selected")
    # F5: the box, then Enter: the strip
    keys("F5"); save("05-copy-box")
    keys("Return"); save("06-copying", 0.3)
    time.sleep(6); save("07-copied")
    # the same again: the conflict question
    keys("ctrl+a", "F5", "Return"); save("08-conflict", 0.6)
    keys("k"); time.sleep(10); save("09-kept-both")
    # a drag of one row onto the host's img/ folder: Esc lets go of the
    # selection first, so the row pressed is what is dragged
    keys("Escape")
    drag(200, 214, 900, 166); save("10-dropped", 1.5)
    keys("Tab"); save("10-remote-active")
    keys("Home", "Down", "Down", "Down", "Return"); save("10-in-img", 0.6)
    keys("BackSpace"); time.sleep(0.6)
    # a rename on the host's side
    keys("Home", "Down", "Down", "F2"); save("11-rename-box")
    keys("ctrl+a"); typ("stylesheets"); keys("Return"); save("12-renamed", 0.8)
    # delete
    keys("F8"); save("13-delete-box")
    keys("Escape")
    # the places
    keys("ctrl+p"); save("14-places")
    keys("Escape")
    # to the terminal and back
    keys("ctrl+shift+e"); save("15-terminal", 0.6)
    keys("ctrl+shift+e"); save("16-back", 0.6)
finally:
    p.terminate(); p.wait(); xvfb.terminate(); xvfb.wait()
err = (OUT / "err.txt").read_text()
if err.strip():
    print("stderr:", err[:2000])
print(f"pictures in {OUT}")
