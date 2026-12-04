#!/usr/bin/env python3
"""What restoring tabs costs a window (docs/tabs.md TB10, docs/tla.md):
the system calls on the state directory as a window starts and claims a
saved window, and as it is closed by its button and keeps its tabs, timed
and listed. Written to hold `Restore`'s rewrite as a step machine
(geng-lang `m4-model-check.md` §MK8 step 4) to the same calls in the same
order, in no more time.

Each trial, on Xvfb with `[tabs] restore = true` and the state directory
under the work directory: a window started, saved, and killed (SIGKILL),
so one saved window waits; then `puritty` started under strace, which
claims it; four seconds later WM_DELETE_WINDOW to it, and strace runs
until it exits. Only the puritty processes this run started are killed.

For each phase, start (the calls in the first three seconds, before the
first save) and close (those after WM_DELETE_WINDOW): the calls on the
state directory, as a list with times and ids taken out, which must be
the same in every trial and across builds; and the time from the first
to the last, whose median is printed. strace slows each call the same
before and after a change, so the time a change adds between calls is
what moves.

    devbox run -- python3 bench/tabs/restoretime.py [TRIALS] [--calls FILE] [--app PATH]   (after app/build.sh)

`--calls FILE` writes the first trial's two lists, to compare builds;
`--app PATH` runs another build than app/puritty.
"""

import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import closeall  # noqa: E402  (its process handling and WM_DELETE_WINDOW)

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402  (its xdotool)
import pixels  # noqa: E402

DISPLAY = closeall.DISPLAY
WORK = closeall.WORK
STATE = closeall.STATE
CALLS = ("openat,flock,close,rename,renameat,renameat2,unlink,unlinkat,getdents64,read,write,"
         "newfstatat,statx,fstat,mkdir,mkdirat,access,faccessat,faccessat2,ftruncate,fsync,fdatasync")
LINE = re.compile(r"^(\d+)\s+(\d+\.\d+)\s+(.*)$")
ID = re.compile(r"\b[0-9a-f]{16}\b")


def calls(trace, since=None, until=None):
    """The state directory's calls in a trace: (time, normalized call)."""
    out = []
    state = str(STATE)
    for line in trace.read_text(errors="replace").splitlines():
        m = LINE.match(line)
        if not m or state not in m.group(3) or "resumed>" in m.group(3):
            continue
        t = float(m.group(2))
        if (since is not None and t < since) or (until is not None and t >= until):
            continue
        text = m.group(3).replace(state, "STATE")
        text = ID.sub("ID", text)
        text = re.sub(r"<unfinished \.\.\.>", "", text)
        text = re.sub(r"\b\d+<", "FD<", text)  # descriptors, as numbered
        text = re.sub(r"= \d+<", "= FD<", text)
        text = re.sub(r"read\(FD<([^>]*)>, \".*?\"(\.\.\.)?, ", r"read(FD<\1>, ..., ", text)
        text = re.sub(r"write\(FD<([^>]*)>, \".*?\"(\.\.\.)?, ", r"write(FD<\1>, ..., ", text)
        text = re.sub(r"st_ino=\d+|st_size=\d+|st_[amc]time=[^,}]*|st_[amc]time_nsec=\d+|st_dev=[^,]*", "", text)
        text = re.sub(r"getdents64\(FD<([^>]*)>, 0x[0-9a-f]+ /\* \d+ entries \*/", r"getdents64(FD<\1>, ...", text)
        out.append((t, text))
    return out


def span(cs):
    return (cs[-1][0] - cs[0][0]) * 1000 if len(cs) > 1 else 0.0


def main():
    args = [a for a in sys.argv[1:]]
    keep = None
    app = str(ROOT / "app" / "puritty")
    if "--calls" in args:
        i = args.index("--calls")
        keep = Path(args[i + 1])
        del args[i:i + 2]
    if "--app" in args:
        i = args.index("--app")
        app = str(Path(args[i + 1]).resolve())
        del args[i:i + 2]
    trials = int(args[0]) if args else 10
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
    starts, closes, lists = [], [], []
    try:
        for t in range(trials):
            shutil.rmtree(WORK / "state", ignore_errors=True)
            subprocess.Popen([app], env=env, stdout=subprocess.DEVNULL, stderr=stderr)
            time.sleep(7.0)  # its first save
            closeall.kill_ours()
            saved = sorted(STATE.glob("*.toml"))
            if len(saved) != 1:
                print(f"trial {t + 1}: {len(saved)} saved, not 1: skipped")
                continue
            trace = WORK / f"trace-{t}.txt"
            began = time.time()
            p = subprocess.Popen(["strace", "-f", "-ttt", "-y", "-s", "0", "-e", "trace=" + CALLS, "-o", str(trace),
                                  app], env=env, stdout=subprocess.DEVNULL, stderr=stderr)
            time.sleep(4.0)
            wins = subprocess.run([xdo, "search", "--onlyvisible", "--name", "."], env=env,
                                  capture_output=True, text=True).stdout.split()
            if len(wins) != 1:
                print(f"trial {t + 1}: {len(wins)} windows, not 1: skipped")
                closeall.kill_ours()
                p.wait()
                continue
            closed = time.time()
            closeall.close_all(wins)
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                closeall.kill_ours()
                p.wait()
                print(f"trial {t + 1}: did not end: skipped")
                continue
            start = calls(trace, since=began, until=began + 3.0)
            close = calls(trace, since=closed)
            kept = len(list(STATE.glob("*.toml")))
            starts.append(span(start))
            closes.append(span(close))
            lists.append(([c for _, c in start], [c for _, c in close]))
            print(f"trial {t + 1}: start {len(start)} calls in {span(start):.2f} ms, "
                  f"close {len(close)} calls in {span(close):.2f} ms, kept {kept}")
    finally:
        closeall.kill_ours()
        xvfb.terminate()
    if not lists:
        print("no trial ran")
        return 1
    same = all(lst == lists[0] for lst in lists)
    print(f"start: median {statistics.median(starts):.2f} ms over {len(starts)} "
          f"(min {min(starts):.2f}, max {max(starts):.2f})")
    print(f"close: median {statistics.median(closes):.2f} ms over {len(closes)} "
          f"(min {min(closes):.2f}, max {max(closes):.2f})")
    print("the calls are the same in every trial" if same else "THE CALLS DIFFER between trials")
    if keep:
        keep.write_text("# start\n" + "\n".join(lists[0][0]) + "\n# close\n" + "\n".join(lists[0][1]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
