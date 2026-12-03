#!/usr/bin/env python3
"""Keys whose tmux names a tmux does not know reach the pane as puritty's
own bytes (docs/tmux.md TM170), on Xvfb with a real tmux under -CC: Shift+
Backspace, Ctrl+Backspace, Ctrl+Shift+A, Ctrl+1 and Ctrl+Escape, which tmux
3.2 to 3.4 (some 3.5 to 3.8) types out as `S-BSpace` and the like, reach a
pane's program as bytes, never as a name's letters; the same key after the
prefix is dropped, as tmux drops a key after the prefix that no binding
takes, and leaves its client in the root table, so the `c` typed next is
the program's, not a new window. Told from the bytes the pane's program read.

    harness/tmuxkeynames.py [TMUX]      (from puritty's devbox, after app/build.sh)

Work in .harness-work/tmuxkeynames/.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxkeynames"
DISPLAY = ":80"
SOCK = "puritty-keynames"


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
    subprocess.run([tmux, "-L", SOCK, "-f", "/dev/null", "new-session", "-d", "-s", "work", "-x", "122", "-y", "33", f"stty raw -echo; cat > {OUT}/read.bin"], env=env, check=True)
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

    def read():
        return (OUT / "read.bin").read_bytes() if (OUT / "read.bin").exists() else b""

    def windows():
        return len(tm("list-windows", "-t", "work").splitlines())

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
        names = [b"S-BSpace", b"C-BSpace", b"C-S-a", b"C-1", b"C-Escape", b"BSpace", b"Escape"]
        for chord in ["shift+BackSpace", "ctrl+BackSpace", "ctrl+shift+a", "ctrl+1", "ctrl+Escape"]:
            before = len(read())
            key(chord)
            time.sleep(0.8)
            got = read()[before:]
            need(got != b"" and not any(n in got for n in names), f"{chord} reaches the pane as bytes: {got!r}")
        before = len(read())
        key("ctrl+b", "shift+BackSpace")
        time.sleep(0.8)
        key("c")
        time.sleep(0.8)
        got = read()[before:]
        need(got == b"c" and windows() == 1, f"after the prefix, the key is dropped and the client is back at root: {got!r}, {windows()} windows")
    finally:
        p.terminate()
        p.wait()
        tm("kill-server")
        xvfb.terminate()
        xvfb.wait()
    err = (OUT / "err.txt").read_text() if (OUT / "err.txt").exists() else ""
    if err.strip():
        print(err[:600])
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
