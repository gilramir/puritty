#!/usr/bin/env python3
"""Several windows closed by their buttons at once (docs/tla.md TL3), as a
taskbar's "Close all windows" or a desktop closing every window does: what
is kept to restore. The rule (docs/tabs.md TB10) is that closing the last
window keeps it, so one window's tabs should be kept.

On Xvfb, `[tabs] restore = true`, the state directory under the work
directory; only the puritty processes this run started are ever killed
(each carries its XDG_STATE_HOME). Each trial opens N windows, waits for
each to save its tabs, then sends WM_DELETE_WINDOW to every one in one
burst on one X connection, and counts the `.toml` files left.

    devbox run -- python3 bench/tabs/closeall.py [N] [TRIALS] [--held SECONDS]   (after app/build.sh)

`--held SECONDS`: this script holds `ending.turn` (an `flock`, as a window
taking its turn does) from just before the windows are closed until
SECONDS later, so that each window gives up its turn after its five
seconds (docs/tla.md TL12, review RV7). The rule is then that at least one
window is kept, and at most N.
"""

import ctypes
import ctypes.util
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402  (its xdotool)
import pixels  # noqa: E402

DISPLAY = ":88"
WORK = ROOT / ".harness-work" / "tabs-closeall"
STATE = WORK / "state" / "puritty" / "windows"


def pids():
    mark = f"XDG_STATE_HOME={WORK / 'state'}".encode()
    found = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            if (d / "comm").read_text().strip() != "puritty":
                continue
            if mark in (d / "environ").read_bytes().split(b"\0"):
                found.append(int(d.name))
        except OSError:
            continue
    return sorted(found)


def kill_ours():
    for p in pids():
        try:
            os.kill(p, signal.SIGKILL)
        except ProcessLookupError:
            pass
    time.sleep(1.0)


class ClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class Event(ctypes.Union):
    _fields_ = [("client", ClientMessage), ("pad", ctypes.c_long * 24)]


def close_all(windows):
    """WM_DELETE_WINDOW to every window, as wmclose.py sends one, flushed once."""
    x = ctypes.CDLL(ctypes.util.find_library("X11"))
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XInternAtom.restype = ctypes.c_ulong
    x.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    x.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
    x.XFlush.argtypes = [ctypes.c_void_p]
    x.XCloseDisplay.argtypes = [ctypes.c_void_p]
    d = x.XOpenDisplay(DISPLAY.encode())
    protocols = x.XInternAtom(d, b"WM_PROTOCOLS", 0)
    delete = x.XInternAtom(d, b"WM_DELETE_WINDOW", 0)
    for w in windows:
        e = Event()
        e.client.type = 33  # ClientMessage
        e.client.window = int(w)
        e.client.message_type = protocols
        e.client.format = 32
        e.client.data[0] = delete
        x.XSendEvent(d, int(w), 0, 0, ctypes.byref(e))
    x.XFlush(d)
    x.XCloseDisplay(d)


def main():
    args = sys.argv[1:]
    held = None
    if "--held" in args:
        i = args.index("--held")
        held = float(args[i + 1])
        del args[i:i + 2]
    n = int(args[0]) if len(args) > 0 else 2
    trials = int(args[1]) if len(args) > 1 else 5
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "config" / "puritty").mkdir(parents=True)
    (WORK / "config" / "puritty" / "config.toml").write_text(
        '[program]\ncommand = ["/bin/sh"]\n\n[tabs]\nrestore = true\n')
    xdo = hosts.xdotool()
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1600x1000x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1",
               PURITTY_DPI="96", LANG="C.UTF-8", HOME=str(WORK), XDG_CONFIG_HOME=str(WORK / "config"),
               XDG_STATE_HOME=str(WORK / "state"), SHELL="/bin/sh", PS1="$ ")
    for k in ("SSH_AUTH_SOCK", "LC_ALL", "ENV", "TMUX"):
        env.pop(k, None)
    stderr = open(WORK / "stderr.txt", "a")

    def windows():
        out = subprocess.run([xdo, "search", "--onlyvisible", "--name", "."], env=env, capture_output=True, text=True)
        return out.stdout.split()

    def files(end):
        return sorted(f.name for f in STATE.glob("*" + end)) if STATE.exists() else []

    kept = []
    try:
        for t in range(trials):
            shutil.rmtree(WORK / "state", ignore_errors=True)
            for _ in range(n):
                subprocess.Popen([str(ROOT / "app" / "puritty")], env=env, stdout=subprocess.DEVNULL, stderr=stderr)
                time.sleep(1.5)
            time.sleep(6.0)  # each window's first save
            wins = windows()
            before = len(files(".toml"))
            if len(wins) != n or before != n:
                print(f"trial {t + 1}: {len(wins)} windows and {before} saved, not {n}: skipped")
                kill_ours()
                continue
            turn = None
            if held is not None:
                turn = os.open(STATE / "ending.turn", os.O_RDWR | os.O_CREAT, 0o644)
                fcntl.flock(turn, fcntl.LOCK_EX)
            close_all(wins)
            if turn is not None:
                time.sleep(held)
                fcntl.flock(turn, fcntl.LOCK_UN)
                os.close(turn)
            time.sleep(4.0)
            left = len(pids())
            k = len(files(".toml"))
            kept.append(k)
            print(f"trial {t + 1}: {n} windows closed at once: running {left}, kept {k}, "
                  f"lock files {len(files('.lock'))}")
            kill_ours()
    finally:
        kill_ours()
        xvfb.terminate()
    if held is None:
        print(f"kept per trial: {kept}  (the rule asks for 1)")
        return 0 if kept and all(k == 1 for k in kept) else 1
    print(f"kept per trial: {kept}  (the turn held {held:g} s: the rule asks for 1 to {n})")
    return 0 if kept and all(1 <= k <= n for k in kept) else 1


if __name__ == "__main__":
    sys.exit(main())
