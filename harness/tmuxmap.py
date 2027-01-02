#!/usr/bin/env python3
"""The map of tmux's sessions (docs/tmux.md TM161), on Xvfb with a real
tmux: two sessions, `work` of three windows (two panes, one, one) and
`other` of two. Each move is made in the map, by the mouse or the keys, and
held to what tmux says it has after; each is put back with `u` and held to
what it had before, its layouts too.

    harness/tmuxmap.py [--no-utf8] [TMUX]      (from puritty's devbox, after app/build.sh)

The map's places are computed here as `TmuxMap.placed` computes them at
9x17 cells and 96 dpi (`card`).
Pictures in .harness-work/tmuxmap/.
"""
import os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

PLAIN = "--no-utf8" in sys.argv  # the control client in no UTF-8 locale (TM183); may run beside the other
OUT = ROOT / ".harness-work" / ("tmuxmap-plain" if PLAIN else "tmuxmap")
DISPLAY = ":73" if PLAIN else ":74"
SOCK = "puritty-map-plain" if PLAIN else "puritty-map"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    (home / "config" / "puritty" / "config.toml").write_text(
        "[window]\ncolumns = 122\nrows = 34\n\n[tmux]\nstart = \"always\"\n\n[debug]\nlog = true\n\n" f'[program]\ncommand = ["sh", "{home}/run.sh"]\n')
    tmux = next((a for a in sys.argv[1:] if not a.startswith("-")), None) or shutil.which("tmux")
    version = tuple(int("".join(c for c in x if c.isdigit())) for x in subprocess.run([tmux, "-V"], capture_output=True, text=True).stdout.split()[1].split("."))
    old = version < (3, 2)
    hosts.XDO = hosts.xdotool()
    shot = OUT / "shot.ppm"
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)

    def tm(*a):
        r = subprocess.run([tmux, "-L", SOCK, *a], env=env, capture_output=True, text=True)
        return r.stdout.rstrip("\n")

    subprocess.run([tmux, "-L", SOCK, "kill-server"], env=env, stderr=subprocess.DEVNULL)
    time.sleep(0.3)
    # %0 %1 in work:0, %2 in work:1, %3 in work:2; %4 in other:0, %5 in other:1
    cat = lambda t: f"sh -c 'echo {t}; exec cat'"
    subprocess.run([tmux, "-L", SOCK, "-f", "/dev/null", "new-session", "-d", "-s", "work", "-n", "edit", "-x", "122", "-y", "33", cat("pane-zero")], env=env, check=True)
    tm("set", "-g", "automatic-rename", "off")
    tm("split-window", "-h", "-t", "work:0", cat("pane-one"))
    tm("new-window", "-d", "-t", "work:1", "-n", "logs", cat("pane-two"))
    tm("new-window", "-d", "-t", "work:2", "-n", "tests", cat("pane-three"))
    tm("new-session", "-d", "-s", "other", "-n", "db", "-x", "122", "-y", "33", cat("pane-four"))
    tm("new-window", "-d", "-t", "other:1", "-n", "shell", cat("pane-five"))
    (home / "run.sh").write_text(f"exec {'env -u LANG -u LC_ALL -u LC_CTYPE ' if PLAIN else ''}{tmux} -L {SOCK} -CC attach -t work\n")
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    def press(*ks):
        subprocess.run([hosts.XDO, "key", "--delay", "80", *ks], env=env)
        time.sleep(0.6)

    def save(name):
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)
        raise SystemExit(f"no picture for {name}")

    def state():
        return {s: [(w.split("\t")[0], w.split("\t")[1].split(",")) for w in windows(s)] for s in tm("list-sessions", "-F", "#{session_name}").split()}

    def windows(s):
        out = []
        for line in tm("list-windows", "-t", s, "-F", "#{window_index}\t#{window_name}").splitlines():
            i, name = line.split("\t")
            out.append(name + "\t" + ",".join(panes(f"{s}:{i}")))
        return out

    def panes(w):
        # as they are on the screen, left to right and down
        rows = [x.split() for x in tm("list-panes", "-t", w, "-F", "#{pane_left} #{pane_top} #{pane_id}").splitlines()]
        return [i for _, _, i in sorted(rows, key=lambda r: (int(r[0]), int(r[1])))]

    def layouts():
        # 3.8's without which pane was active last, which a swap forgets
        return re.sub(r'"l":\d+,', "", tm("list-windows", "-a", "-F", "#{session_name} #{window_name} #{window_layout}"))

    # where the map draws: a card is 236 wide after a gap of 16, a head 24 high
    # over 140 of panes; a row 30 of its name, then its cards
    def card(row, col):
        # the window's padding first, 11 and 5
        return 11 + 22 + 16 + col * 252, 5 + 48 + row * 216 + 30

    def pane(row, col, fx, fy=0.5):
        x, y = card(row, col)
        return int(x + 3 + 230 * fx), int(y + 24 + 137 * fy)

    def head(row, col):
        x, y = card(row, col)
        return x + 60, y + 11

    def gap(row, col):
        x, y = card(row, col)
        return x - 8, y + 80

    def mouse(*a):
        subprocess.run([hosts.XDO, *map(str, a)], env=env)

    def drag(a, b, name=None, drop=True):
        mouse("mousemove", "--window", wid, *a)
        time.sleep(0.2)
        mouse("mousedown", 1)
        for i in range(1, 11):
            mouse("mousemove", "--window", wid, a[0] + (b[0] - a[0]) * i // 10, a[1] + (b[1] - a[1]) * i // 10)
            time.sleep(0.04)
        time.sleep(0.3)
        if name:
            save(name)
        if not drop:
            press("Escape")
        mouse("mouseup", 1)
        time.sleep(1.0)

    wrong = []

    def need(ok, why):
        print("ok  " if ok else "FAIL", why, flush=True)
        if not ok:
            wrong.append(why)

    def diff(a, b):
        return " | ".join(f"{x}  ->  {y}" for x, y in zip(a.splitlines(), b.splitlines()) if x != y)

    def moves(name, act, want, undo=True):
        was, lay = state(), layouts()
        act()
        got = state()
        need(want(got), f"{name}{'' if want(got) else ': ' + str(got)}")
        if undo:
            press("u")
            time.sleep(0.8)
            need(state() == was and layouts() == lay, f"{name}, put back{'' if state() == was else ': ' + str(state())}{'' if layouts() == lay else ': layouts differ: ' + diff(lay, layouts())}")
            if state() != was:
                raise SystemExit("not put back, the rest is off")

    p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        # the bar's button opens it, Esc closes it, and the key opens it
        save("00-bar")
        mouse("mousemove", "--window", wid, 384 if version >= (3, 8) else 348, 575)  # ⊞, after + and, from 3.8, ◳
        mouse("click", 1)
        time.sleep(1.2)
        save("01-open")
        need(Image.open(OUT / "01-open.png").getpixel((60, 310)) != Image.open(OUT / "00-bar.png").getpixel((60, 310)), "the bar's button opens the map")
        press("Escape")
        save("01-shut")
        need(Image.open(OUT / "01-shut.png").crop((0, 0, 1100, 560)).tobytes() == Image.open(OUT / "00-bar.png").crop((0, 0, 1100, 560)).tobytes(), "and Esc closes it")
        # puritty's menu, by Ctrl and the right button over the panes, and by
        # the lambda at the bar's start, in the interface's font (TM185, SG41)
        bar, above = Image.open(OUT / "00-bar.png").convert("RGB"), (0, 0, 1100, 560)
        part = lambda name, box: Image.open(OUT / f"{name}.png").convert("RGB").crop(box).tobytes()
        mouse("mousemove", "--window", wid, 400, 200)
        mouse("keydown", "ctrl", "click", 3, "sleep", 1, "keyup", "ctrl")
        time.sleep(0.6)
        save("01-menu")
        need(part("01-menu", (420, 210, 560, 400)) != bar.crop((420, 210, 560, 400)).tobytes(), "Ctrl and the right button, held a second, show the menu over the panes")
        mouse("mousemove", "--window", wid, 450, 282)
        time.sleep(0.6)
        save("01-menu-hover")
        need(part("01-menu-hover", (410, 270, 430, 290)) != part("01-menu", (410, 270, 430, 290)), "the item under the pointer is marked")
        press("Escape")
        save("01-menu-shut")
        need(part("01-menu-shut", above) == bar.crop(above).tobytes(), "and Esc leaves nothing of it")
        inks = set(bar.crop((11, 566, 38, 583)).getdata())
        need((0x30, 0x30, 0x30) in inks and (0xBC, 0xBC, 0xBC) in inks and len(inks) > 4, f"the bar begins with the lambda, its edges smooth: {len(inks)} inks")
        mouse("mousemove", "--window", wid, 24, 575)
        time.sleep(0.6)
        save("01-lambda-lit")
        need((255, 255, 255) in set(Image.open(OUT / "01-lambda-lit.png").convert("RGB").crop((11, 566, 38, 583)).getdata()), "which is lit under the pointer")
        mouse("click", 1)
        time.sleep(0.8)
        save("01-lambda-menu")
        need(part("01-lambda-menu", (20, 400, 120, 560)) != bar.crop((20, 400, 120, 560)).tobytes(), "a click on it shows the menu above the bar")
        mouse("click", 1)
        mouse("mousemove", "--window", wid, 400, 200)
        time.sleep(0.8)
        save("01-lambda-shut")
        need(part("01-lambda-shut", (0, 0, 880, 590)) == bar.crop((0, 0, 880, 590)).tobytes(), "and another closes it, nothing left")
        press("ctrl+shift+m")
        time.sleep(1)
        first = state()
        need(first == {"other": [("db", ["%4"]), ("shell", ["%5"])], "work": [("edit", ["%0", "%1"]), ("logs", ["%2"]), ("tests", ["%3"])]}, f"the sessions begin as made {'' if not wrong else first}")
        # tmux lists sessions by name: other is row 0, work row 1
        moves("a pane to another's right edge", lambda: drag(pane(1, 0, 0.25), pane(1, 1, 0.9), "02-drag-edge"),
              lambda g: g["work"] == [("edit", ["%1"]), ("logs", ["%2", "%0"]), ("tests", ["%3"])])
        moves("a pane above another, in another session", lambda: drag(pane(1, 0, 0.75), pane(0, 0, 0.5, 0.1)),
              lambda g: g["other"][0][1] == ["%1", "%4"] and g["work"][0][1] == ["%0"])
        moves("two panes swapped by the middle", lambda: drag(pane(1, 0, 0.25), pane(1, 2, 0.5)),
              lambda g: g["work"][0][1] == ["%3", "%1"] and g["work"][2][1] == ["%0"])
        moves("a pane to a window between two", lambda: drag(pane(1, 0, 0.25), gap(1, 1), "03-drag-between"),
              lambda g: [w[1] for w in g["work"]] == [["%1"], ["%0"], ["%2"], ["%3"]])
        moves("a pane to a window first in another session", lambda: drag(pane(1, 0, 0.25), gap(0, 0)),
              lambda g: [w[1] for w in g["other"]] == [["%0"], ["%4"], ["%5"]])
        moves("a window moved in its session", lambda: drag(head(1, 2), gap(1, 0), "04-drag-window"),
              lambda g: [w[0] for w in g["work"]] == ["tests", "edit", "logs"])
        moves("a window to another session, before its last", lambda: drag(head(1, 1), gap(0, 1)),
              lambda g: [w[0] for w in g["other"]] == ["db", "logs", "shell"] and [w[0] for w in g["work"]] == ["edit", "tests"])
        if old:
            before = state()
            drag(pane(1, 0, 0.25), pane(1, 0, 0.6, 0.95), "05-same-window-refused")
            need(state() == before, "a pane is not joined to its own window before 3.2")
        else:
            moves("a pane below its neighbor in its own window", lambda: drag(pane(1, 0, 0.25), pane(1, 0, 0.75, 0.95)),
                  lambda g: g["work"][0][1] == ["%1", "%0"])
        # Esc on the way, and a drag that is no drag
        before = state()
        drag(pane(1, 0, 0.25), pane(1, 1, 0.9), drop=False)
        need(state() == before, "Esc on the way moves nothing")
        mouse("mousemove", "--window", wid, *pane(1, 1, 0.5))
        mouse("mousedown", 1)
        mouse("mousemove_relative", 2, 1)
        mouse("mouseup", 1)
        time.sleep(0.8)
        need(state() == before, "a press that moves 2 pixels is a click")
        # by the keys: the pane chosen (%2) picked up, right to tests, its left
        press("space", "Right")
        save("06-held-by-keys")
        press("Tab", "Tab", "Return")
        time.sleep(0.8)
        need([w[1] for w in state()["work"]] == [["%0", "%1"], ["%2", "%3"]], f"a pane by the keys, its window closed {state()['work']}")
        save("07-closed-window")
        press("u")
        time.sleep(0.6)
        need([w[1] for w in state()["work"]] == [["%0", "%1"], ["%2", "%3"]], "which is not put back")
        # find
        press("slash")
        mouse("type", "--delay", "40", "pane-four")
        time.sleep(0.6)
        save("08-find")
        press("Escape")
        # the last window of puritty's own session stays
        tm("kill-window", "-t", "work:tests")
        time.sleep(1)
        before = state()
        drag(head(1, 0), gap(0, 0), "09-last-window-refused")
        need(state() == before, "the last window of puritty's session is not taken from it")
        # a double click goes there, and the map closes
        x, y = pane(0, 1, 0.5)
        mouse("mousemove", "--window", wid, x, y)
        mouse("click", "--repeat", 2, "--delay", 90, 1)
        time.sleep(1.5)
        save("10-gone-there")
        need(tm("list-clients", "-F", "#{session_name} #{window_name}") == "other shell", "a double click goes to the pane " + tm("list-clients", "-F", "#{session_name} #{window_name}"))
        # the key again, Enter on what is chosen, and typing reaches no pane
        was = tm("capture-pane", "-p", "-t", "%5")
        press("ctrl+shift+m")
        time.sleep(0.8)
        press("x")
        need(tm("capture-pane", "-p", "-t", "%5") == was, "what is typed on the map reaches no pane")
        press("Escape")
        save("11-closed")
        # a new window whose first output is as wide as the window, as zsh's
        # mark and blanks are, comes before tmux says its size, as over a
        # slow link: made unseen here, then shown (TM186)
        tm("new-window", "-d", "-t", "other:7", "sh -c 'printf \"%%%121s\\r \\rready> \" \"\"; exec cat'")
        time.sleep(1)
        tm("select-window", "-t", "other:7")
        time.sleep(1)
        save("12-new-window")
        first = Image.open(OUT / "12-new-window.png").convert("RGB")
        ground = first.getpixel((600, 300))
        ink = lambda box: sum(c != ground for c in first.crop(box).getdata())
        need("ready>" in tm("capture-pane", "-p", "-t", "other:") and ink((11, 5, 74, 23)) > 50 and ink((120, 5, 1090, 60)) == 0, "a new window's prompt is at the left")
        # the menu's New tab is puritty's: its program again, another client
        # of tmux's here, and no window of tmux's (TB50)
        was = tm("list-windows", "-a")
        mouse("mousemove", "--window", wid, 400, 200)
        mouse("keydown", "ctrl", "click", 3, "keyup", "ctrl")
        time.sleep(0.6)
        press("Down", "Down", "Down")
        save("13-menu")
        press("Return")
        time.sleep(2.5)
        save("14-new-tab")
        need(len(tm("list-clients").splitlines()) == 2 and len(tm("list-windows", "-a").splitlines()) == len(was.splitlines()), "New tab in the menu opens a tab of puritty's, and no window of tmux's")
        press("ctrl+shift+t")
        time.sleep(2.5)
        need(len(tm("list-clients").splitlines()) == 3 and len(tm("list-windows", "-a").splitlines()) == len(was.splitlines()), "and so does Ctrl+Shift+T")
        need(tm("list-sessions") != "", "the server lives")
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
