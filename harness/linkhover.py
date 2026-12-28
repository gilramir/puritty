#!/usr/bin/env python3
"""A link under the pointer (docs/claude-code.md CL14), on Xvfb: a program
prints a web address, an OSC 8 link whose text is another address, and one
no click opens. Each case has a display and a home of its own, and they
run at once:

- plain   the terminal's own; `hover`, the default
- tmux    the same in a pane of `tmux -CC`
- mouse   the program takes the mouse: Ctrl alone is its own, Ctrl+Shift opens
- ctrl    `[links] show = "ctrl"`: nothing until Ctrl is held
- never   `[links] show = "never"`: nothing

A blue line comes under the link and goes as the pointer leaves it, or the
window; with Ctrl held, and no motion, the address's box is in the corner
and the pointer a hand; a click then opens what was shown (a
stand-in `xdg-open`).

The pictures are in .harness-work/linkhover/CASE/.

    harness/linkhover.py      (from puritty's devbox, after app/build.sh)
"""
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "linkhover"
CASES = ["plain", "tmux", "mouse", "ctrl", "never"]
BLUE = (0x00, 0x78, 0xD4)
ROWS, COLS = 20, 80


CURSOR = """
import ctypes as c, hashlib
class I(c.Structure):
    _fields_ = [("x", c.c_short), ("y", c.c_short), ("w", c.c_ushort), ("h", c.c_ushort), ("xh", c.c_ushort), ("yh", c.c_ushort),
                ("serial", c.c_ulong), ("px", c.POINTER(c.c_ulong)), ("atom", c.c_ulong), ("name", c.c_char_p)]
x, f = c.CDLL("libX11.so.6"), c.CDLL("libXfixes.so.3")
x.XOpenDisplay.restype = c.c_void_p
f.XFixesGetCursorImage.argtypes, f.XFixesGetCursorImage.restype = [c.c_void_p], c.POINTER(I)
i = f.XFixesGetCursorImage(x.XOpenDisplay(None)).contents
print(i.w, i.h, hashlib.sha1(repr([i.px[k] for k in range(i.w * i.h)]).encode()).hexdigest()[:12])
"""


class Case:
    def __init__(self, i, name, fonts):
        self.name, self.out, self.wrong = name, OUT / name, []
        home = self.home = self.out / "home"
        (home / "config" / "puritty").mkdir(parents=True)
        (home / "bin").mkdir()
        self.opened = home / "opened.txt"
        (home / "bin" / "xdg-open").write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{self.opened}"\n')
        (home / "bin" / "xdg-open").chmod(0o755)
        mouse = "\\033[?1000h\\033[?1006h" if name == "mouse" else ""
        (home / "show.sh").write_text(
            f"printf '{mouse}\\033[H\\033[2J'\n"
            "printf 'see https://example.com/build/42. now\\r\\n\\r\\n'\n"
            "printf 'then \\033]8;;https://evil.example/x\\033\\\\https://github.com\\033]8;;\\033\\\\ and\\r\\n\\r\\n'\n"
            "printf '\\033]8;;javascript:alert(1)\\033\\\\nothing opens this\\033]8;;\\033\\\\\\r\\n'\n"
            "stty -echo 2>/dev/null; exec cat >/dev/null\n")
        self.sock = f"puritty-links-{os.getpid()}-{i}"
        self.tmux = shutil.which("tmux")
        run = f'["sh", "{home}/show.sh"]'
        more = ""
        if name == "tmux":
            (home / "run.sh").write_text(f"exec {self.tmux} -L {self.sock} -f /dev/null -CC new -s s 'sh {home}/show.sh'\n")
            run, more = f'["sh", "{home}/run.sh"]', '[tmux]\nstart = "always"\n\n'
        if name in ("ctrl", "never"):
            more = f'[links]\nshow = "{name}"\n\n'
        (home / "config" / "puritty" / "config.toml").write_text(f"[window]\ncolumns = {COLS}\nrows = {ROWS}\n\n{more}[program]\ncommand = {run}\n")
        self.display = f":{170 + i}"
        self.shot = self.out / "shot.ppm"
        self.env = dict(os.environ, DISPLAY=self.display, FONTCONFIG_FILE=fonts, PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8", HOME=str(home),
                        XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"), PURITTY_SHOT=str(self.shot), SHELL="/bin/sh",
                        PATH=f"{home / 'bin'}:{os.environ['PATH']}")
        for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
            self.env.pop(k, None)

    def do(self, *a):
        return subprocess.run([hosts.XDO, *a], env=self.env, capture_output=True, text=True, timeout=20).stdout

    def need(self, ok, why):
        print(f"{'ok  ' if ok else 'WRONG'} {self.name}: {why}", flush=True)
        if not ok:
            self.wrong.append(why)

    def save(self, name):
        time.sleep(0.7)
        for _ in range(10):
            try:
                im = Image.open(self.shot).convert("RGB")
                im.save(self.out / f"{name}.png")
                return im
            except OSError:
                time.sleep(0.2)
        raise RuntimeError(f"no picture for {name}")

    def to(self, col, row):
        self.do("mousemove", "--window", self.wid, str(int(self.x0 + (col + 0.5) * self.cw)), str(int(self.y0 + (row + 0.5) * self.ch)))

    def lined(self, im):
        """The cells with the blue line under them, (row, first, last)."""
        got = []
        for row in range(ROWS):
            y = self.y0 + (row + 1) * self.ch - 1
            cells = [c for c in range(COLS) if im.getpixel((int(self.x0 + (c + 0.5) * self.cw), y)) == BLUE]
            if cells:
                got.append((row, cells[0], cells[-1]))
        return got

    def boxed(self, im):
        """Whether the address's box, the overlay's color, is at the bottom left."""
        y = self.y0 + ROWS * self.ch - 12 - (self.ch if self.name == "tmux" else 0)
        return im.getpixel((self.x0 + 4, y)) != self.background


    def cursor(self):
        """The pointer's picture as the X server has it, by XFixes, hashed.
        The system's python, since the libraries are the system's."""
        got = subprocess.run(["/usr/bin/python3", "-c", CURSOR], env={"DISPLAY": self.display}, capture_output=True, text=True, timeout=20)
        if got.returncode:
            raise RuntimeError("no pointer read: " + got.stderr[-200:])
        return got.stdout.strip()

    def run(self):
        xvfb = subprocess.Popen(["Xvfb", self.display, "-screen", "0", "1200x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)
        p = subprocess.Popen([str(ROOT / "app/puritty"), "terminal"], env=self.env, stdout=subprocess.DEVNULL, stderr=open(self.out / "err.txt", "w"))
        try:
            time.sleep(4 if self.name == "tmux" else 2.5)
            self.wid = self.do("search", "--sync", "--class", "puritty").split()[0]
            self.do("windowfocus", "--sync", self.wid)
            self.do("mousemove", "--window", self.wid, "400", "300")
            im = self.save("0-start")
            self.ch, self.cw = im.size[1] // ROWS, im.size[0] // COLS
            self.x0, self.y0 = (im.size[0] - COLS * self.cw) // 2, (im.size[1] - ROWS * self.ch) // 2
            self.background = im.getpixel((self.x0 + 400, self.y0 + 9 * self.ch))
            self.check()
        except Exception as e:
            self.need(False, f"{type(e).__name__}: {e}")
        finally:
            p.terminate()
            p.wait()
            if self.name == "tmux":
                subprocess.run([self.tmux, "-L", self.sock, "kill-server"], env=self.env, stderr=subprocess.DEVNULL)
            xvfb.terminate()
            xvfb.wait()
        return self.wrong

    def said(self):
        return self.opened.read_text().split() if self.opened.exists() else []

    def check(self):
        web, osc, bad = [(0, 4, 31)], [(2, 5, 22)], [4]
        keys = ["ctrl", "shift"] if self.name == "mouse" else ["ctrl"]
        hover = self.name in ("plain", "tmux", "mouse")
        self.to(10, 0)
        im = self.save("1-over-address")
        self.need(self.lined(im) == (web if hover else []), f"over the address: {self.lined(im)}")
        self.need(not self.boxed(im), "no box without Ctrl")
        self.to(10, 2)
        im = self.save("2-over-link")
        self.need(self.lined(im) == (osc if hover else []), f"over the program's link: {self.lined(im)}")
        plain = self.cursor()
        if self.name == "mouse":
            self.do("keydown", "ctrl")
            im = self.save("3-ctrl-alone")
            self.need(not self.boxed(im), "Ctrl alone, the program's own click, shows no address")
            self.do("keyup", "ctrl")
        for k in keys:
            self.do("keydown", k)
        im = self.save("4-held")
        shows = self.name != "never"
        self.need(self.lined(im) == (osc if shows else []) and self.boxed(im) == shows, f"with {'+'.join(keys)} held: {self.lined(im)}, box {self.boxed(im)}")
        self.need((self.cursor() != plain) == shows, "the pointer is a hand" if shows else "the pointer stays as it was")
        self.do("click", "1")
        time.sleep(0.6)
        self.need(self.said() == ["https://evil.example/x"], f"the click opened {self.said()}")
        self.to(5, bad[0])
        im = self.save("5-over-refused")
        self.need(self.lined(im) == [] and not self.boxed(im), "a link no click opens is not shown as one")
        for k in keys:
            self.do("keyup", k)
        self.to(10, 0)
        self.save("6-again")
        self.need(self.cursor() == plain, "the pointer as it was once the keys are let go")
        self.do("mousemove", "1150", "780")
        im = self.save("7-left")
        self.need(self.lined(im) == [], "nothing once the pointer has left the window")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    hosts.XDO = hosts.xdotool()
    fonts = str(pixels.write_fonts_conf())
    cases = [Case(i, n, fonts) for i, n in enumerate(CASES)]
    with ThreadPoolExecutor(len(cases)) as pool:
        wrong = [w for got in pool.map(Case.run, cases) for w in got]
    print("WRONG" if wrong else "ok", OUT)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
