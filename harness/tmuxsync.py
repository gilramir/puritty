#!/usr/bin/env python3
"""Synchronized output (mode 2026) in tmux's panes holds the window's
frame (docs/tmux.md TM169), on Xvfb with a real tmux under -CC and
`frames.sync_timeout_ms` set to 3000: a pane on the screen that sets 2026,
prints a red block and waits a second and a half is not drawn with the
block until it ends 2026; one that never ends it is drawn once the timeout
is past; a pane in another window holding 2026 holds nothing back here.
Told from the picture: red cells.

    harness/tmuxsync.py [TMUX]      (from puritty's devbox, after app/build.sh)

Pictures in .harness-work/tmuxsync/.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxsync"
DISPLAY = ":79"
SOCK = "puritty-sync"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    config = home / "config" / "puritty" / "config.toml"
    body = f'[window]\ncolumns = 122\nrows = 34\n\n[program]\ncommand = ["sh", "{home}/run.sh"]\n\n[tmux]\nstart = "always"\n\n[frames]\nsync_timeout_ms = 3000\n'
    config.write_text(body)
    tmux = sys.argv[1] if len(sys.argv) > 1 else shutil.which("tmux")
    hosts.XDO = hosts.xdotool()
    shot = OUT / "shot.ppm"
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)

    def tm(*a):
        return subprocess.run([tmux, "-L", SOCK, *a], env=env, capture_output=True, text=True).stdout.rstrip("\n")

    tm("kill-server")
    time.sleep(0.3)
    subprocess.run([tmux, "-L", SOCK, "-f", "/dev/null", "new-session", "-d", "-s", "work", "-x", "122", "-y", "33", "sh"], env=env, check=True)
    (home / "run.sh").write_text(f"exec {tmux} -L {SOCK} -CC attach -t work\n")
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    wrong = []

    def need(ok, why):
        print("ok  " if ok else "FAIL", why, flush=True)
        if not ok:
            wrong.append(why)

    def key(*ks):
        subprocess.run([hosts.XDO, "key", "--delay", "60", *ks], env=env)

    def shown(name):
        for _ in range(10):
            try:
                im = Image.open(shot).convert("RGB")
                im.save(OUT / f"{name}.png")
                break
            except OSError:
                time.sleep(0.2)
        w, h = im.size
        return sum(1 for x in range(0, w, 4) for y in range(0, h, 4)
                   for r, g, b in [im.getpixel((x, y))] if r > 150 and g < 130 and b < 130 and abs(g - b) < 20) > 20

    def run(target, ending):
        script = home / f"block-{ending}.sh"
        end = "printf '\\033[?2026l'" if ending == "ends" else ":"
        script.write_text("printf '\\033[H\\033[2J'; sleep 0.5; printf '\\033[?2026h\\033[41m%40s\\033[0m' ''; "
                          f"sleep 1.5; {end}; sleep 30\n")
        tm("send-keys", "-t", target, f"clear; sh {script}", "Enter")

    def panes():
        return len(tm("list-panes", "-t", "work").splitlines())

    def start():
        p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "a"))
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        return p, wid

    p, wid = start()
    try:
        run("work:0", "ends")
        time.sleep(1.2)
        need(not shown("01-held"), "a pane holding 2026 is not drawn with its block")
        time.sleep(1.8)
        need(shown("02-ended"), "it is drawn once it ends 2026")
        tm("send-keys", "-t", "work:0", "C-c", "")
        tm("new-window", "-d", "-t", "work:1", "sh")
        time.sleep(1)
        run("work:1", "never")
        time.sleep(1)
        tm("send-keys", "-t", "work:0", "clear; printf '\\033[41m%40s\\033[0m' ''", "Enter")
        time.sleep(1)
        need(shown("03-other-window"), "a pane in another window holding 2026 holds nothing here")
        tm("send-keys", "-t", "work:0", "clear", "Enter")
        tm("kill-window", "-t", "work:1")
        time.sleep(1)
        need(not shown("04-cleared"), "the block cleared")
        run("work:0", "never")
        time.sleep(1.5)
        need(not shown("05-never-early"), "a pane that never ends 2026: held at first")
        time.sleep(3.5)
        need(shown("06-never-late"), "and drawn once the timeout is past")
    finally:
        p.terminate()
        p.wait()
        tm("kill-server")
        xvfb.terminate()
        xvfb.wait()
    err = (OUT / "err.txt").read_text()
    if err.strip():
        print(err[:600])
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
