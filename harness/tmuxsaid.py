#!/usr/bin/env python3
"""What tmux says stands out in puritty's tab bar (docs/tmux.md TM168), on
Xvfb with a real tmux: a binding's error (prefix-n with one window: "no next
window") and, from tmux 3.4, a binding's display-message (before it tmux
sends a control client nothing for one) are drawn in message-style, black
on yellow, at the bar's right; tmux's status-right is not. Told from the
picture: a yellow cell at the bar's right edge.

    harness/tmuxsaid.py [TMUX]      (from puritty's devbox, after app/build.sh)

Pictures in .harness-work/tmuxsaid/.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxsaid"
DISPLAY = ":78"
SOCK = "puritty-said"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    config = home / "config" / "puritty" / "config.toml"
    body = f'[window]\ncolumns = 122\nrows = 34\n\n[program]\ncommand = ["sh", "{home}/run.sh"]\n\n[tmux]\nstart = "always"\n'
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
    subprocess.run([tmux, "-L", SOCK, "-f", "/dev/null", "new-session", "-d", "-s", "work", "-x", "122", "-y", "33", "cat"], env=env, check=True)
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
        # message-style's yellow in the bar's last rows, near its right edge
        w, h = im.size
        return any(r > 150 and g > 120 and b < 140 for x in range(w - 60, w - 4) for y in range(h - 18, h - 2)
                   for r, g, b in [im.getpixel((x, y))])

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
        tm("set", "-g", "status-right", "right side")
        time.sleep(1)
        need(not shown("01-before"), "status-right is not in message-style")
        key("ctrl+b", "n")
        time.sleep(1)
        need(shown("02-no-next"), "prefix-n with one window: tmux's error stands out")
        key("Escape")
        time.sleep(0.8)
        need(not shown("03-key"), "the next key takes it away")
        version = tm("-V").split()[-1]
        if version.startswith("next-") or version >= "3.4":
            tm("bind", "m", "display-message", "hello there")
            time.sleep(0.5)
            key("ctrl+b", "m")
            time.sleep(1)
            need(shown("04-display"), "a binding's display-message stands out")
        else:
            print("--  ", f"display-message: tmux {version} sends a control client nothing for it")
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
