#!/usr/bin/env python3
"""Run puritty on Xvfb with border.py for each `[window] padding`, capture
the window and measure the gaps between the cells and its edges
(docs/renderer.md R36). MODE natural leaves the window the size puritty
asks for; full sizes it to the screen, as a maximized window is. Xvfb's
DPI does not reach puritty, which works at 96. Pictures go to
.harness-work/border/.

usage (from puritty's devbox, after app/build.sh):
    probes/border/sweep.py SCREENWxH DPI FONTPT MODE PAD...
    probes/border/sweep.py 1920x1080 96 11 full 8 6 4
A PAD of - leaves the setting out: puritty's default."""
import os, struct, subprocess, sys, tempfile, time, getpass
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
import pixels, hosts

HERE = Path(__file__).resolve().parent
APP = ROOT / "app" / "puritty"
WORK = ROOT / ".harness-work" / "border"
scr, dpi, pt, mode, pads = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5:]
SW, SH = map(int, scr.split("x"))

def xvfb():
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", f"{scr}x24", "-nolisten", "tcp", "-dpi", str(dpi)],
                         pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(w)
    with os.fdopen(r) as f:
        return p, ":" + f.readline().strip()

def read_xwd(data):
    h = struct.unpack(">25I", data[:100])
    hsize, w, ht, bpl, ncol = h[0], h[4], h[5], h[12], h[19]
    bo = h[7]
    px = data[hsize + 12 * ncol:]
    rgb = bytearray()
    for y in range(ht):
        row = px[y * bpl: y * bpl + 4 * w]
        for x in range(w):
            b = row[4*x:4*x+4]
            rgb += bytes((b[2], b[1], b[0])) if bo == 0 else bytes((b[1], b[2], b[3]))
    return w, ht, bytes(rgb)

WORK.mkdir(parents=True, exist_ok=True)
xdo = hosts.xdotool()
X, disp = xvfb()
try:
    for pad in pads:
        home = Path(tempfile.mkdtemp(prefix="border-"))
        (home / "c/puritty").mkdir(parents=True)
        (home / "c/puritty/config.toml").write_text(
            (f'[window]\npadding = {pad}\n\n' if pad != '-' else '') + f'[font]\nfamily = "Fira Code"\nsize = {pt}\n\n'
            f'[program]\ncommand = ["{HERE / "border.py"}"]\n')
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "c"), USER=getpass.getuser(), DISPLAY=disp)
        p = subprocess.Popen(["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=4G", str(APP)], env=env,
                             stdout=subprocess.DEVNULL, stderr=open(home / "err", "w"))
        try:
            time.sleep(3)
            win = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True,
                                 text=True, timeout=10).stdout.split()[0]
            if mode == "full":
                subprocess.run([xdo, "windowmove", win, "0", "0"], env=env)
                subprocess.run([xdo, "windowsize", win, str(SW), str(SH)], env=env, check=True)
                time.sleep(1.5)
            w, h, rgb = read_xwd(subprocess.run(["xwd", "-silent", "-id", win, "-display", disp], capture_output=True).stdout)
            out = WORK / f"{mode}-{scr}-{dpi}dpi-{pt}pt-pad{pad}.png"
            pixels.write_png(out, w, h, rgb)
            at = lambda x, y: rgb[3*(y*w+x):3*(y*w+x)+3]
            bg = at(0, h // 2)
            mid = h // 2
            xs = [x for x in range(w) if at(x, mid) != bg]
            ys = [y for y in range(h) if at(w // 2, y) != bg]
            l, r_ = xs[0], w - 1 - xs[-1]
            t, b = ys[0], h - 1 - ys[-1]
            print(f"pad {pad:>2}pt: window {w}x{h}  gaps L{l} R{r_} T{t} B{b} px  -> {out.name}", flush=True)
        finally:
            p.terminate(); p.wait(5)
finally:
    X.kill()
