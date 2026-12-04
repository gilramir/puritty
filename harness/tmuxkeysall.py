#!/usr/bin/env python3
"""Every chord puritty names for tmux, pressed through puritty under -CC on
Xvfb with a real tmux (docs/tmux.md TM171). Phase A: with no binding, each
reaches the pane's program as bytes and never as a tmux name's letters
(`S-BSpace`, TM170); one that reaches it as nothing is listed (puritty's
own shortcuts take some). Phase B: each named-key and letter chord bound
in the root table (`bind -n`) runs its binding when pressed: before 3.5
tmux lists `C-M-a` as `M-C-a`, and puritty must find it under that name.

    harness/tmuxkeysall.py [TMUX]      (from puritty's devbox, after app/build.sh)

Work in .harness-work/tmuxkeysall/.
"""
import os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxkeysall"
DISPLAY = ":81"
SOCK = "puritty-keysall"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    config = home / "config" / "puritty" / "config.toml"
    body = f'[window]\ncolumns = 122\nrows = 34\n\n[program]\ncommand = ["sh", "{home}/run.sh"]\n\n[tmux]\nstart = "always"\n'
    # puritty's own shortcuts off, so that every chord is tmux's
    body += "\n[keys]\n" + "".join(f'{k} = ""\n' for k in "new_tab close_tab rename_tab color_tab reopen_tab files next_waiting map next_tab previous_tab next_tab_always previous_tab_always move_tab_right move_tab_left copy paste paste_selection search settings mark_log".split())
    if os.environ.get("KEYSALL_LOG"):
        # puritty's diagnostic log, in home/.local/state/puritty/logs
        body += "\n[debug]\nlog = true\n"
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

    named = {"F1": "F1", "F2": "F2", "F3": "F3", "F4": "F4", "F5": "F5", "F6": "F6", "F7": "F7", "F8": "F8", "F9": "F9", "F10": "F10",
             "F11": "F11", "F12": "F12", "Up": "Up", "Down": "Down", "Left": "Left", "Right": "Right", "Home": "Home", "End": "End",
             "Prior": "PPage", "Next": "NPage", "Insert": "IC", "Delete": "DC", "Tab": "Tab", "Return": "Enter", "KP_Enter": "KPEnter",
             "Escape": "Escape", "BackSpace": "BSpace"}
    punct = {"1": "1", "2": "2", "3": "3", "4": "4", "5": "5", "6": "6", "7": "7", "8": "8", "9": "9", "0": "0",
             "minus": "-", "equal": "=", "bracketleft": "[", "bracketright": "]", "backslash": "\\", "semicolon": ";",
             "apostrophe": "'", "comma": ",", "period": ".", "slash": "/", "grave": "`", "space": "Space"}
    combos = [(c, a, s) for c in (0, 1) for a in (0, 1) for s in (0, 1)]

    def spec(c, a, s, k):
        return "+".join((["ctrl"] if c else []) + (["alt"] if a else []) + (["shift"] if s else []) + [k])

    def lead(c, a):
        return ("C-" if c else "") + ("M-" if a else "")

    # (xdotool chord, the name puritty gives tmux, or None when it has none to bind by)
    chords = []
    for x, n in named.items():
        for c, a, s in combos:
            if x == "Tab" and s:
                chords.append((spec(c, a, s, x), lead(c, a) + "BTab"))
            else:
                chords.append((spec(c, a, s, x), lead(c, a) + ("S-" if s else "") + n))
    for x in "abcdefghijklmnopqrstuvwxyz":
        for c, a, s in combos:
            if not (c or a) or (c and not a and not s and x == "b"):
                # plain text has no name; Ctrl+B is the prefix
                continue
            name = lead(c, a) + ("S-" if s and c else "") + (x.upper() if s and not c else x)
            chords.append((spec(c, a, s, x), name))
    for x, n in punct.items():
        for c, a in [(1, 0), (0, 1), (1, 1)]:
            if (c, a) == (1, 0) and x in ("equal", "minus", "0"):
                # puritty's zoom, which no setting moves
                continue
            chords.append((spec(c, a, 0, x), lead(c, a) + n))
    if os.environ.get("KEYSALL_ONLY"):
        # some chords alone, to look into one: KEYSALL_ONLY="ctrl+shift+t ctrl+a"
        only = os.environ["KEYSALL_ONLY"].split()
        chords = [c for c in chords if c[0] in only]
    looks_named = re.compile(rb"(?:[CMS]-)+\S|BSpace|KPEnter|PPage|NPage|BTab|Escape|Enter|Space")

    def mark(i):
        tm("send-keys", "-t", "work", "-l", f"<{i}>")

    p, wid = start()
    try:
        # phase A: nothing bound; each chord's bytes, between markers
        for i, (x, n) in enumerate(chords):
            key(x)
            time.sleep(0.2)
            mark(i)
        time.sleep(1)
        data = read()
        empty, at = [], 0
        for i, (x, n) in enumerate(chords):
            m = f"<{i}>".encode()
            j = data.find(m, at)
            if j < 0:
                need(False, f"A: the marker after {x} never came")
                break
            got = data[at:j]
            at = j + len(m)
            if looks_named.search(got):
                need(False, f"A: {x} ({n}) reached the pane as a name's letters: {got!r}")
            elif got == b"":
                empty.append(x)
        need(True, f"A: {len(chords)} chords, none as a name's letters" if not wrong else f"A: {len(chords)} chords")
        print("     reached the pane as nothing:", " ".join(empty) or "none", flush=True)
        # phase B: every chord bound in root to set @hit to its index, then
        # puritty started again, since it reads tmux's tables on attach and
        # after its own commands, not after another client's (TM171)
        p.terminate()
        p.wait()
        bound = []
        for i, (x, n) in enumerate(chords):
            if x in empty or n is None:
                continue
            arg = n[:-1] + "\\;" if n.endswith(";") else n
            r = subprocess.run([tmux, "-L", SOCK, "bind", "-n", arg, "set", "-g", "@hit", str(i)], env=env, capture_output=True, text=True)
            if r.returncode == 0:
                bound.append((i, x, n))
        # names tmux takes as one key (`C-i` and Tab, `C-m` and Enter):
        # the last bound has it, so only a binding still listed is tried
        listed = tm("list-keys", "-T", "root")
        kept = {int(m) for m in re.findall(r"set-option -g @hit (\d+)", listed)}
        bound = [b for b in bound if b[0] in kept]
        p, wid = start()
        for i, x, n in bound:
            key(x)
            time.sleep(0.3)
            hit = tm("show", "-gv", "@hit")
            if hit != str(i):
                need(False, f"B: {x} bound as {n} did not run its binding (@hit {hit!r})")
        bound = len(bound)
        need(not any(w.startswith("B:") for w in wrong), f"B: {bound} chords bound in root, each ran its binding")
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
