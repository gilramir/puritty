#!/usr/bin/env python3
"""Search in the panes of `tmux -CC` (docs/tmux.md TM160), on Xvfb with a
real tmux: two panes, the right one with 300 numbered lines and two needles
far up, the left one with a needle of its own.

- Ctrl+Shift+F, a query: the newest needle of the active pane, its pane
  scrolled to it; Enter the older one; Ctrl+Shift+C copies it.
- What is typed reaches no program; Esc closes the bar.
- In the other pane, its own needle and not the first pane's.
- A query found nowhere says in how many lines.
- In copy mode Ctrl+Shift+F opens no bar.

The pictures are in .harness-work/tmuxsearch/.

    harness/tmuxsearch.py      (from puritty's devbox, after app/build.sh)
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxsearch"
DISPLAY = ":75"
SOCK = "puritty-search"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    (home / "config" / "puritty" / "config.toml").write_text("[window]\ncolumns = 110\nrows = 30\n\n[tmux]\nstart = \"always\"\n\n[debug]\nlog = true\n\n"
        f'[program]\ncommand = ["sh", "{home}/run.sh"]\n')
    tmux = shutil.which("tmux")
    (home / "right.sh").write_text("i=1; while [ $i -le 300 ]; do case $i in 40) echo 'needle-old here';; 120) echo 'NEEDLE-new here';; *) echo line $i;; esac; i=$((i+1)); done; exec cat\n")
    (home / "left.sh").write_text("i=1; while [ $i -le 100 ]; do case $i in 20) echo 'left-needle here';; *) echo left $i;; esac; i=$((i+1)); done; exec cat\n")
    # -CC's session: the panes' own commands, so nothing typed is needed
    (home / "other.sh").write_text("echo first; echo 'far-needle in another window'; echo last; exec cat\n")
    (home / "run.sh").write_text(f"exec {tmux} -L {SOCK} -f /dev/null -CC new -s s 'sh {home}/left.sh' \\; split-window -h 'sh {home}/right.sh'"
                                 f" \\; new-window -d -n other 'sh {home}/other.sh'\n")
    shot = OUT / "shot.ppm"
    hosts.XDO = hosts.xdotool()
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)
    subprocess.run([tmux, "-L", SOCK, "kill-server"], env=env, stderr=subprocess.DEVNULL)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    def press(*ks):
        subprocess.run([hosts.XDO, "key", "--delay", "80", *ks], env=env)
        time.sleep(0.6)

    def typ(t):
        subprocess.run([hosts.XDO, "type", "--delay", "40", t], env=env)
        time.sleep(0.6)

    def save(name):
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)
        raise SystemExit(f"no picture for {name}")

    def tm(*a):
        return subprocess.run([tmux, "-L", SOCK, *a], env=env, capture_output=True, text=True).stdout

    wrong = []

    def need(ok, why):
        if not ok:
            wrong.append(why)

    p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        save("0-start")
        right = [l.split() for l in tm("list-panes", "-F", "#{pane_id} #{pane_active} #{pane_left}").splitlines()]
        need(len(right) == 2, f"two panes: {right}")
        rid = next((r[0] for r in right if r[1] == "1"), "")
        lid = next((r[0] for r in right if r[1] == "0"), "")
        before = tm("capture-pane", "-p", "-t", rid)
        press("ctrl+shift+f")
        typ("needle")
        save("1-newest")
        press("Return")
        save("2-older")
        press("shift+Return")
        save("3-newer")
        need(tm("capture-pane", "-p", "-t", rid) == before, "what was typed reached the program")
        press("Return")
        press("ctrl+shift+c")
        press("Escape")
        save("4-closed")
        press("ctrl+shift+v")
        time.sleep(0.6)
        need("needle" in tm("capture-pane", "-p", "-t", rid), "the copied match was not pasted")
        need("needle-old" not in tm("capture-pane", "-p", "-t", rid).splitlines()[-1], "more than the match was copied")
        # the other pane
        tm("select-pane", "-t", lid)
        time.sleep(0.8)
        press("ctrl+shift+f")
        typ("needle")
        save("5-other-pane")
        press("Return")
        save("6-no-older-in-it")
        for _ in range(6):
            press("BackSpace")
        typ("nowhere")
        save("7-not-found")
        press("Escape")
        # copy mode
        tm("copy-mode", "-t", lid)
        time.sleep(0.8)
        press("ctrl+shift+f")
        save("8-copy-mode")
        press("Escape")
        tm("send-keys", "-X", "-t", lid, "cancel")
        time.sleep(0.8)
        # every pane (TM167): the key again in the bar lists the lines of
        # all the session's panes; Enter goes to the other window's
        press("ctrl+shift+f")
        typ("far-needle")
        press("ctrl+shift+f")
        time.sleep(1.5)
        save("9-every-pane")
        press("Return")
        time.sleep(1.2)
        save("10-gone-there")
        shown = tm("list-clients", "-F", "#{window_name}").strip()
        need(shown == "other", f"Enter on the line goes to its window ({shown})")
        press("Escape")
    finally:
        p.terminate()
        p.wait()
        tm("kill-server")
        xvfb.terminate()
        xvfb.wait()
    for w in wrong:
        print("WRONG", w)
    err = (OUT / "err.txt").read_text()
    print(err[:600])
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
