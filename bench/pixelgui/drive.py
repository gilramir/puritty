#!/usr/bin/env python3
"""A PixelGUI program in puritty (docs/pixelgui.md): puritty on Xvfb runs
the test app in app/ under rec.py, which records what the app writes and
what reaches it; this records puritty's CPU time, its diagnostic log (the
probes and ignored sequences) and, with --shot, its frames as PNGs once a
second, into .harness-work/pixelgui/NAME/. apc.py then sums up the
pictures sent.

The app is PixelGUI's own, installed once (its postinstall fetches
PixelGUI's patched Electron, about 120 MB, into ~/.cache/pixel):

    cd bench/pixelgui/app && nix shell nixpkgs#nodejs_24 -c sh -c 'npm install && npx tsc -p .'

Then, from puritty's devbox:

    python3 bench/pixelgui/drive.py NAME [--files] [--shm] [--shot] [--perf]
        [--env TERMINAL_BROWSER_PRESENT=patched] [--resize AT:WxH]
        [--key AT:KEY] [--mouse AT] [--seconds S] [--hold H]
    python3 -I bench/pixelgui/apc.py .harness-work/pixelgui/NAME

The app animates a bar for S seconds (PIX_SECONDS), then holds one frame
for H (PIX_HOLD); with PIX_SCENE=mouse it shows six boxes lit by the
pointer and writes each pointer event to events.txt. --files and --shm turn
on [images] read_files and read_shared_memory; TERMINAL_BROWSER_PRESENT
is PixelGUI's own choice of presenter. Stops what it started.
"""
import argparse, os, shutil, subprocess, sys, time
from pathlib import Path

PUR = Path(__file__).resolve().parent.parent.parent
HERE = PUR / "bench" / "pixelgui"
sys.path.insert(0, str(PUR / "harness"))
from reload import save_png  # noqa: E402
NODE = subprocess.run(["nix", "build", "--no-link", "--print-out-paths", "nixpkgs#nodejs_24"],
                      capture_output=True, text=True, check=True).stdout.split()[-1] + "/bin"

def whole_ppm(data):
    parts = data[:64].split(maxsplit=4)
    if len(parts) < 5 or parts[0] != b"P6":
        return None
    w, h = int(parts[1]), int(parts[2])
    at = data.index(parts[3], len(parts[0]) + len(parts[1]) + len(parts[2])) + len(parts[3]) + 1
    if len(data) - at != w * h * 3:
        return None
    return [data[at + y * w * 3:at + (y + 1) * w * 3] for y in range(h)]

def cpu(pid):
    f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")

ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("--files", action="store_true"); ap.add_argument("--shot", action="store_true")
ap.add_argument("--env", nargs="*", default=[]); ap.add_argument("--display", default=":87")
ap.add_argument("--columns", default="100"); ap.add_argument("--rows", default="30")
ap.add_argument("--resize", default=None, help="AT:WxH");ap.add_argument("--key", default=None, help="AT:KEY")
ap.add_argument("--perf", action="store_true")
ap.add_argument("--shm", action="store_true")
ap.add_argument("--puritty", default=str(PUR / "app/puritty"))
ap.add_argument("--mouse", default=None, help="AT: hover each box, click two, then sweep")
ap.add_argument("--seconds", default="6"); ap.add_argument("--hold", default="4")
a = ap.parse_args()
work = PUR / ".harness-work" / "pixelgui" / a.name
shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
(work / "config.toml").write_text(
    f"[window]\ncolumns = {a.columns}\nrows = {a.rows}\n\n[images]\nread_files = {'true' if a.files else 'false'}\n"
    f"read_shared_memory = {'true' if a.shm else 'false'}\n\n"
    "[debug]\nlog = true\nonly = \"app\"\n")
env = dict(os.environ, DISPLAY=a.display, PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
           XDG_STATE_HOME=str(work / "state"), PATH=NODE + ":" + os.environ["PATH"],
           PIX_SECONDS=a.seconds, PIX_HOLD=a.hold)
for k in ("LC_ALL", "TMUX", "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "KITTY_WINDOW_ID", "SSH_CONNECTION", "SSH_TTY", "SSH_CLIENT"):
    env.pop(k, None)
for kv in a.env:
    k, v = kv.split("=", 1); env[k] = v
shot = work / "shot.ppm"
env["PIX_EVENTS"] = str(work / "events.txt")
if a.shot:
    env["PURITTY_SHOT"] = str(shot)
xvfb = subprocess.Popen(["Xvfb", a.display, "-screen", "0", "1600x1000x24", "-nolisten", "tcp"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.7)
cmd = ["python3", str(HERE / "rec.py"), str(work / "rec"),
       NODE + "/node", str(HERE / "app/node_modules/@zenbu-labs/pixel/dist/bin.js"), str(HERE / "app")]
app = subprocess.Popen([a.puritty, "--config", str(work / "config.toml"), "--title", "pixtest",
                        "--", *cmd], env=env, cwd=str(HERE / "app"), stdout=subprocess.DEVNULL,
                       stderr=open(work / "stderr.txt", "w"))
sys.path.insert(0, str(PUR / "bench/tmux"))
from show import xdotool  # noqa: E402
XDO = xdotool()
win = subprocess.run([XDO, "search", "--sync", "--name", "pixtest"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
subprocess.run([XDO, "windowfocus", "--sync", win], env=env)
acts = []
if a.resize:
    at, wh = a.resize.split(":"); acts.append((float(at), [XDO, "windowsize", "--sync", win, *wh.split("x")]))
if a.mouse:
    # boxes: padding 16, a text row, a gap of 12; 80 wide, 8 apart; the
    # window's own padding of 5 pixels around the frame
    def at(x, y):
        return ["mousemove", "--window", win, str(x + 5), str(y + 5), "sleep", "0.3"]
    plan = []
    for i in range(6):
        plan += at(16 + i * 88 + 40, 75)
    for i in (2, 4):
        plan += at(16 + i * 88 + 40, 75) + ["click", "1", "sleep", "0.3"]
    sweep = []
    for k in range(300):
        sweep += ["mousemove", "--window", win, str(20 + k * 2), str(200 + (k % 7)), "sleep", "0.005"]
    # a drag from box 0 to box 1, then the wheel up 3 and down 3 over box 5
    drag = at(56, 75) + ["mousedown", "1", "sleep", "0.2"]
    for k in range(1, 11):
        drag += ["mousemove", "--window", win, str(61 + k * 9), "80", "sleep", "0.03"]
    drag += ["mouseup", "1", "sleep", "0.3"]
    wheel = at(16 + 5 * 88 + 40, 75) + ["click", "4", "sleep", "0.1", "click", "4", "sleep", "0.1", "click", "4", "sleep", "0.1",
                                        "click", "5", "sleep", "0.1", "click", "5", "sleep", "0.1", "click", "5", "sleep", "0.3"]
    acts.append((float(a.mouse), [XDO, *plan, *sweep, *drag, *wheel, "sleep", "0.5"]))
if a.key:
    at, k = a.key.split(":"); acts.append((float(at), [XDO, "key", "--window", win, k]))
perf = subprocess.Popen(["perf", "record", "-F", "999", "-o", str(work / "perf.data"), "-p", str(app.pid)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if a.perf else None
t0 = time.monotonic(); c0 = cpu(app.pid); c1 = c0; n = 0
limit = 60
try:
    while time.monotonic() - t0 < limit:
        time.sleep(1.0)
        for act in list(acts):
            if time.monotonic() - t0 >= act[0]:
                subprocess.run(act[1], env=env); acts.remove(act); print("did", " ".join(act[1][1:6]), "...", flush=True)
        try:
            c1 = cpu(app.pid)
        except (OSError, IndexError):
            break
        if not os.path.exists(work / "rec.out"):
            continue
        if a.shot:
            for _ in range(5):
                try:
                    rows = whole_ppm(shot.read_bytes())
                except (OSError, ValueError):
                    rows = None
                if rows:
                    break
                time.sleep(0.1)
            if rows:
                n += 1
                save_png(work / f"{n:02d}.png", rows)
        # the recorder ends when the app does; puritty stays with its tab
        if subprocess.run(["pgrep", "-f", str(work / "rec")], capture_output=True).returncode:
            break
finally:
    if perf:
        perf.send_signal(2); perf.wait()
    app.terminate()
    try:
        app.wait(timeout=10)
    except subprocess.TimeoutExpired:
        app.kill()
    xvfb.terminate(); xvfb.wait()
print(f"{a.name}: wall {time.monotonic()-t0:.1f}s, puritty cpu {c1-c0:.2f}s, shots {n}")
