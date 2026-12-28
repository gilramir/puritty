#!/usr/bin/env python3
"""The mouse on customize-mode's headings (docs/tmux.md TM182), on Xvfb
with real tmuxes, each on a display of its own and all at once: a double
click on "Session Options" opens it, another folds it, neither asks
anything; Enter there still asks for a new option on 3.8, as tmux's does;
tmux is asked whether it was set.

The pictures are in .harness-work/tmuxcustomize/VERSION/.

    harness/tmuxcustomize.py      (from puritty's devbox, after app/build.sh)
"""
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxcustomize"
BUILDS = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "puritty" / "tmux" / "build"
VERSIONS = ["3.2a", "3.4", "3.6a", "3.8"]


def run(version, display, fonts):
    out = OUT / version
    home = out / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    tmux = str(BUILDS / version / "bin" / "tmux")
    sock = f"puritty-customize-{version}"
    (home / "run.sh").write_text(f"exec {tmux} -L {sock} -f /dev/null -CC new -s s cat\n")
    (home / "config" / "puritty" / "config.toml").write_text(
        "[window]\ncolumns = 100\nrows = 30\n\n[tmux]\nstart = \"always\"\n\n" f'[program]\ncommand = ["sh", "{home}/run.sh"]\n')
    shot = out / "shot.ppm"
    env = dict(os.environ, DISPLAY=display, FONTCONFIG_FILE=fonts, PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)
    wrong = []

    def do(*a):
        return subprocess.run([hosts.XDO, *a], env=env, capture_output=True, text=True, timeout=20).stdout

    def tm(*a):
        return subprocess.run([tmux, "-L", sock, *a], env=env, capture_output=True, text=True).stdout

    def save(name):
        time.sleep(0.8)
        for _ in range(10):
            try:
                im = Image.open(shot).convert("RGB")
                im.save(out / f"{name}.png")
                return im
            except OSError:
                time.sleep(0.2)
        raise RuntimeError(f"no picture for {name}")

    def same(a, b):
        return ImageChops.difference(a, b).getbbox() is None

    xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1280x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(out / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = do("search", "--sync", "--class", "puritty").split()[0]
        do("windowfocus", "--sync", wid)
        do("key", "--delay", "80", "ctrl+b", "C")
        time.sleep(1.2)
        # the second row of the list, its first under the box's top edge
        do("key", "--delay", "80", "Down")
        folded = save("0-folded")
        cell = folded.size[1] / 31
        do("mousemove", "--window", wid, "150", str(int(cell * 2.5) + 5))
        do("click", "--repeat", "2", "--delay", "90", "1")
        opened = save("1-opened")
        if same(folded, opened):
            wrong.append("a double click on the heading changed nothing")
        time.sleep(0.6)
        do("click", "--repeat", "2", "--delay", "90", "1")
        again = save("2-folded-again")
        if not same(folded, again):
            wrong.append("a second double click did not fold it as it was")
        do("key", "Return")
        save("3-enter")
        do("type", "--delay", "40", "mine hello")
        do("key", "Return")
        time.sleep(0.8)
        said = tm("show-options", "-g", "@mine") + tm("show-options", "-t", "s", "@mine")
        if ("hello" in said) != (version == "3.8"):
            wrong.append(f"Enter on the heading: tmux says {said!r}")
        save("4-added")
    except Exception as e:
        wrong.append(f"{type(e).__name__}: {e}")
    finally:
        p.terminate()
        p.wait()
        tm("kill-server")
        xvfb.terminate()
        xvfb.wait()
    return version, wrong


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    hosts.XDO = hosts.xdotool()
    fonts = str(pixels.write_fonts_conf())
    with ThreadPoolExecutor(len(VERSIONS)) as pool:
        results = list(pool.map(lambda a: run(a[1], f":{160 + a[0]}", fonts), enumerate(VERSIONS)))
    for version, wrong in results:
        print(f"{'WRONG' if wrong else 'ok   '} tmux {version} {'; '.join(wrong)}")
    print("pictures in", OUT)
    return 1 if any(w for _, w in results) else 0


if __name__ == "__main__":
    sys.exit(main())
