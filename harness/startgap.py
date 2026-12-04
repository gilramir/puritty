#!/usr/bin/env python3
"""config.toml written as a window starts (docs/tla.md TL8): is the write
seen? A terminal reads the file at start and watches its directory later
(docs/settings.md ST3); a write between the two has no change to wake it.

Each trial starts puritty on Xvfb with a black background, rewrites
config.toml by a rename, as puritty's own writers do (ST6), with a red one
a given time after the start, waits, and reads the window's own picture
(PURITTY_SHOT): red is the write seen, black is the write missed. The
delays run from 0 to 1.2 s. Measured with strace, the read and the watch
are 18 ms apart on a warm start and 409 ms on a cold one, so a delay seldom
lands between them; `--at-read` writes instead as soon as puritty has read
the file (inotify's IN_CLOSE_NOWRITE on it), which lands there each time.

usage (from puritty's devbox, after app/build.sh):
    harness/startgap.py [--at-read] [TRIALS-PER-DELAY]
"""

import ctypes
import ctypes.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import pixels  # noqa: E402
import reload  # noqa: E402

APP = ROOT / "app" / "puritty"
WORK = ROOT / ".harness-work" / "startgap"
DISPLAY = ":84"
DELAYS = [0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.2]
BLACK = '[colors]\nbackground = "#000000"\n'
RED = '[colors]\nbackground = "#ff0000"\n'


def red_share(rows):
    if not rows:
        return None
    total = red = 0
    for row in rows[::7]:
        for x in range(0, len(row), 3 * 7):
            total += 1
            if row[x] > 200 and row[x + 1] < 60 and row[x + 2] < 60:
                red += 1
    return red / total


IN_CLOSE_NOWRITE = 0x10


def watch_read(path):
    """An inotify descriptor told when `path` is closed after a read."""
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    fd = libc.inotify_init()
    libc.inotify_add_watch(fd, str(path).encode(), IN_CLOSE_NOWRITE)
    return fd


def trial(env0, delay, n):
    home = WORK / (f"read-{n}" if delay is None else f"d{int(delay * 1000)}-{n}")
    shutil.rmtree(home, ignore_errors=True)
    config = home / "config" / "puritty"
    config.mkdir(parents=True)
    path = config / "config.toml"
    path.write_text(BLACK)
    shot = home / "shot.ppm"
    env = dict(env0, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot))
    fd = watch_read(path) if delay is None else None
    p = subprocess.Popen([str(APP), "--", "sh", "-c", "exec sleep 600"], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if fd is None:
        time.sleep(delay)
    else:
        os.read(fd, 4096)  # puritty has read the file
        os.close(fd)
    new = path.with_name("config.toml.new-trial")
    new.write_text(RED)
    os.replace(new, path)
    time.sleep(2.5)
    share = red_share(reload.read_ppm(shot))
    p.terminate()
    try:
        p.wait(5)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
    return share


def main():
    args = [a for a in sys.argv[1:] if a != "--at-read"]
    at_read = "--at-read" in sys.argv[1:]
    trials = int(args[0]) if args else 3
    if not APP.exists():
        sys.exit("startgap.py: build app/puritty first (app/build.sh)")
    WORK.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1",
               PURITTY_DPI="96", LANG="C.UTF-8")
    for k in ("LC_ALL", "TMUX"):
        env.pop(k, None)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    missed = 0
    try:
        for d in ([None] if at_read else DELAYS):
            seen = []
            for n in range(trials):
                share = trial(env, d, n)
                seen.append("seen" if share is not None and share > 0.5 else "MISSED")
            missed += seen.count("MISSED")
            when = "as soon as puritty read it" if d is None else f"{int(d * 1000):5d} ms after the start"
            print(f"written {when}: {' '.join(seen)}")
    finally:
        xvfb.terminate()
        xvfb.wait()
    print(f"missed {missed} of {(1 if at_read else len(DELAYS)) * trials}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
