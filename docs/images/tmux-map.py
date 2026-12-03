#!/usr/bin/env python3
"""The site's picture of the map of tmux's sessions (docs/images/tmux-map.png,
the home page's tmux section; docs/tmux.md TM161): tmux 3.8 with the
sessions of Gilbert's mock-up (`work`, `database`, `release`), each pane a
program named as the mock-up names it, showing a few lines; puritty
attached with `tmux -CC`, the map opened with Ctrl+Shift+M, Claude Code's
pane picked up by Space and held at the left edge of the next window's
pane, so the landing and the rail's tmux command show. In Ghostty's colors and Fira
Code; the picture is puritty's own (PURITTY_SHOT), on Xvfb.

Each "program" is a script that prints its lines and waits on its input,
run by `exec -a NAME bash`, since tmux names a pane's command by its
command line's first word.

    devbox run -- python3 docs/images/tmux-map.py
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from reload import read_ppm, save_png  # noqa: E402

DISPLAY = ":89"
SOCK = "puritty-map-picture"
WORK = ROOT / ".harness-work" / "tmux-map-picture"
OUT = Path(__file__).resolve().parent / "tmux-map.png"
COLS, ROWS = int(os.environ.get("MAP_COLS", "124")), int(os.environ.get("MAP_ROWS", "44"))

# each pane: the program's name, and what it shows
PANES = {
    "claude": "● Reading TmuxMode.geng\n  3 files, 1,204 lines\n\n◉ waiting on you",
    "zsh": "$ git status --short\n M app/src/Main.geng\n$",
    "nvim": "  1 module Menu\n  2 import Config\n  3 type Does\n  4     = Starts",
    "tail": "11:08:56 GET /guide\n11:08:57 GET /tmux\n11:09:02 GET /",
    "htop": "CPU ▇▇▇▁▁ 41%\nMem ▇▇▇▇▁ 9.2G",
    "make": "$ make test\nOK, 851 passed",
    "psql": "web=# select count(*)\n 48213",
    "ls": "$ ls\nassets css img",
    "ssh": "$ ssh db-01\ndb-01$",
    "less": "RELEASE NOTES\n\n0.4.0\n- the map",
    "git": "✓ done in 4m 12s\n  12 files changed",
}


def program(name, text, n):
    """A script named for the program: its lines, then a wait on input."""
    d = WORK / f"bin{n}"
    d.mkdir(parents=True, exist_ok=True)
    f = d / name
    f.write_text("#!/bin/sh\nprintf '%s\\n' " + " ".join("'" + l.replace("'", "'\\''") + "'" for l in text.split("\n")) + "\nwhile read x; do :; done\n")
    f.chmod(0o755)
    return str(f)


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    shot = WORK / "shot.ppm"
    (WORK / "config.toml").write_text(
        f'[window]\ncolumns = {COLS}\nrows = {ROWS}\n\n[font]\nfamily = "Fira Code"\nsize = 12\n\n'
        '[colors]\nscheme = "ghostty"\n\n[tmux]\nstart = "always"\n')
    conf = WORK / "tmux.conf"
    conf.write_text(f'set -g default-shell {shutil.which("bash")}\nset -g status-right " tmux 3.8 "\nset -g automatic-rename on\n')
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1",
               PURITTY_DPI="120", LANG="C.UTF-8", PURITTY_SHOT=str(shot),
               # a home of its own: puritty restores the last window's size
               # from its state, which must not be the user's
               HOME=str(WORK / "home"), XDG_STATE_HOME=str(WORK / "home" / "state"), XDG_CONFIG_HOME=str(WORK / "home" / "config"))
    for k in ("LC_ALL", "TMUX", "TMUX_PANE", "ENV"):
        env.pop(k, None)
    tmux = shutil.which("tmux", path=env["PATH"])
    bash = shutil.which("bash", path=env["PATH"])
    t = [tmux, "-L", SOCK, "-f", str(conf)]
    tm = lambda *a: subprocess.run([*t, *a], env=env, capture_output=True, text=True, check=True).stdout
    n = [0]

    def run(name):
        n[0] += 1
        # named in its command line, which tmux reads its name from
        return f"exec -a {name} {bash} {program(name, PANES[name], n[0])}"

    hosts.XDO = hosts.xdotool()
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "2400x2400x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    app = None
    try:
        time.sleep(0.6)
        size = ["-x", str(COLS), "-y", str(ROWS - 1)]
        # the mock-up's sessions: work's editor is claude | (nvim / zsh)
        tm("new-session", "-d", "-s", "work", "-n", "editor", *size, run("claude"))
        tm("split-window", "-h", "-t", "work:editor", run("nvim"))
        tm("split-window", "-v", "-t", "work:editor.1", run("zsh"))
        tm("new-window", "-d", "-t", "work:1", "-n", "logs", run("tail"))
        tm("split-window", "-v", "-d", "-t", "work:logs", run("htop"))
        tm("new-window", "-d", "-t", "work:2", "-n", "tests", run("make"))
        tm("new-session", "-d", "-s", "database", "-n", "psql", *size, run("psql"))
        tm("split-window", "-h", "-d", "-t", "database:psql", run("ssh"))
        tm("new-window", "-d", "-t", "database:1", "-n", "shell", run("ls"))
        tm("new-session", "-d", "-s", "release", "-n", "notes", *size, run("less"))
        tm("split-window", "-v", "-d", "-t", "release:notes", run("git"))
        tm("select-pane", "-t", "work:editor.0")
        time.sleep(0.8)
        app = subprocess.Popen([str(ROOT / "app" / "puritty"), "--config=" + str(WORK / "config.toml"), "--title=tmux",
                                "--", *t, "-CC", "attach", "-t", "work"], env=env,
                               stdout=subprocess.DEVNULL, stderr=open(WORK / "stderr.txt", "w"))
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        # the map, then claude's pane picked up and held over the logs
        # window's pane, at its left edge
        steps = [["ctrl+shift+m"], ["space"], ["Right"], ["Right"], ["Tab", "Tab"]]
        for keys in steps[: int(os.environ.get("MAP_STEPS", len(steps)))]:
            subprocess.run([hosts.XDO, "key", "--delay", "120", *keys], env=env)
            time.sleep(1.2)
        rows = read_ppm(shot)
        if not rows:
            raise SystemExit("puritty drew no picture")
        save_png(OUT, rows)
        print(OUT)
    finally:
        subprocess.run([*t, "kill-server"], env=env, capture_output=True)
        if app:
            app.terminate()
            app.wait()
        xvfb.terminate()
        xvfb.wait()


if __name__ == "__main__":
    main()
