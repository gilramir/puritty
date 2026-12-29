#!/usr/bin/env python3
"""The folder picker's two boxes (docs/sftp.md FT52, the code review's
PS13), puritty --try-folder-picker on Xvfb driven with xdotool: the path
box's selection copied and cut to the clipboard, which xclip reads back and
this holds to what was selected; a path pasted; a long new folder's name
typed and selected. Each step's picture is written to
.harness-work/pickerfield/ to look at: the selection drawn, the name
clipped to its box with its end cut by `…`.

    harness/pickerfield.py      (from puritty's devbox, after app/build.sh)
"""
import os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixels
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".harness-work" / "pickerfield"; OUT.mkdir(parents=True, exist_ok=True)
DISPLAY = ":77"
xdo = subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"], capture_output=True, text=True, check=True).stdout.split()
xdo = [l for l in xdo if not l.endswith("-man")][0] + "/bin/xdotool"
env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8")
env.pop("LC_ALL", None)
home = OUT / "home"; shutil.rmtree(home, ignore_errors=True); (home / "config" / "puritty").mkdir(parents=True)
shot = home / "shot.ppm"
env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
def keys(*ks): subprocess.run([xdo, "key", "--delay", "60"] + list(ks), env=env); time.sleep(0.6)
def typ(t): subprocess.run([xdo, "type", "--delay", "30", t], env=env); time.sleep(0.6)
def clip(): return subprocess.run(["xclip", "-o", "-selection", "clipboard"], env=env, capture_output=True, text=True).stdout
def setclip(t): subprocess.run(["xclip", "-i", "-selection", "clipboard"], env=env, input=t, text=True); time.sleep(0.3)
def save(name): time.sleep(0.4); Image.open(shot).save(OUT / f"{name}.png"); print("shot", name)
p = subprocess.Popen([str(ROOT / "app/puritty"), "--try-folder-picker"], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
try:
    time.sleep(3)
    wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True).stdout.split()[0]
    subprocess.run([xdo, "windowfocus", "--sync", wid], env=env); time.sleep(0.5)
    save("0-open")
    keys("ctrl+l"); save("1-path")
    keys("End", "shift+Home"); save("2-path-selected")
    keys("ctrl+c"); copied = clip()
    keys("End", "shift+Left", "shift+Left", "shift+Left", "ctrl+x"); cut = clip(); save("3-path-cut")
    setclip("/srv/pasted/here/")
    keys("ctrl+a", "ctrl+v"); save("4-path-pasted")
    keys("Escape"); time.sleep(0.3)
    keys("ctrl+n"); typ("a-folder-name-that-is-much-longer-than-the-box-it-is-typed-into-so-it-must-scroll-or-clip-somewhere-sensible")
    save("5-name-long")
    keys("shift+Home"); save("6-name-selected")
finally:
    p.terminate(); p.wait(); xvfb.terminate(); xvfb.wait()
fails = [f"{what}: the clipboard has {got!r}, not {want!r}" for what, got, want in [("Ctrl+C of the whole path", copied, "/srv/www/site"), ("Ctrl+X of its last three", cut, "ite")] if got != want]
for f in fails:
    print("FAIL", f)
print(f"{2 - len(fails)} of 2 clipboard checks pass; pictures in {OUT}")
sys.exit(1 if fails else 0)
