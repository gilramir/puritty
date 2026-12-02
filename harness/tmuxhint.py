#!/usr/bin/env python3
"""The keys shown after tmux's prefix (docs/tmux.md TM162), on Xvfb with a
real tmux: none before the second, shown after it, the key that follows
does what it would and takes them away; a quick key shows nothing; Esc and
a click take them away; a table a binding opens shows its own; none with
`key_hints = false`. Told from the picture: the box's border row.

    harness/tmuxhint.py [TMUX]      (from puritty's devbox, after app/build.sh)

Pictures in .harness-work/tmuxhint/.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxhint"
DISPLAY = ":76"
SOCK = "puritty-hint"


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
    tm("bind", "-T", "mine", "x", "display-message", "hello")
    tm("bind", "y", "switch-client", "-T", "mine")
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
        # the box's border: a column through the panes has an accent pixel
        return any(im.getpixel((600, y))[2] > 150 and im.getpixel((600, y))[0] < 90 for y in range(5, 560))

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
        need(not shown("01-before"), "nothing before the prefix")
        key("ctrl+b")
        time.sleep(0.4)
        need(not shown("02-soon"), "nothing at 0.4 s")
        time.sleep(1.6)
        need(shown("03-shown"), "the keys after a second")
        key("quotedbl")
        time.sleep(1)
        need(panes() == 2 and not shown("04-split"), f"the key after them splits, and they go ({panes()} panes)")
        key("ctrl+b", "percent")
        time.sleep(2)
        need(panes() == 3 and not shown("05-quick"), f"a quick key shows nothing ({panes()} panes)")
        key("ctrl+b")
        time.sleep(2)
        need(shown("06-again"), "the keys again")
        key("Escape")
        time.sleep(0.8)
        need(not shown("07-escape") and panes() == 3, "Esc takes them away")
        key("ctrl+b")
        time.sleep(2)
        subprocess.run([hosts.XDO, "mousemove", "--window", wid, "100", "60", "click", "1"], env=env)
        time.sleep(0.8)
        need(not shown("08-click"), "so does a click")
        key("Escape")
        time.sleep(0.5)
        key("ctrl+b", "y")
        time.sleep(2)
        need(shown("09-own-table"), "a table a binding opens shows its own")
        key("Escape")
        time.sleep(0.5)
        p.terminate()
        p.wait()
        config.write_text(body + "key_hints = false\n")
        p, wid = start()
        key("ctrl+b")
        time.sleep(2)
        need(not shown("10-off"), "none with key_hints = false")
        key("quotedbl")
        time.sleep(1)
        need(panes() == 4, f"and the key still splits ({panes()} panes)")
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
