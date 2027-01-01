#!/usr/bin/env python3
"""The pointer's shape over a dialog (the code review's MB19): puritty on
Xvfb, its cursor's image read back with XFixes. Over the terminal it is
the text pointer; with the rename box up (Ctrl+Shift+R), or the folder
picker (--try-folder-picker), it must be the arrow, which is a different
image. Before MB19 the pointer's shape asked a list of dialogs of its own
that left out the rename box and the picker, and the text pointer stayed.
So must it be over a question of the built-in ssh client's, here a key's
passphrase, asked as it logs in to a local sshd.

    harness/dialogpointer.py [PURITTY]    (from puritty's devbox, after app/build.sh)
"""
import ctypes, ctypes.util, getpass, hashlib, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixels
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packages" / "ssh" / "tests"))
import sshd  # noqa: E402
APP = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "app" / "puritty"); DISPLAY = ":79"
xdo = [l for l in subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"], capture_output=True, text=True, check=True).stdout.split() if not l.endswith("-man")][0] + "/bin/xdotool"
class Img(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short), ("width", ctypes.c_ushort), ("height", ctypes.c_ushort),
                ("xhot", ctypes.c_ushort), ("yhot", ctypes.c_ushort), ("serial", ctypes.c_ulong), ("pixels", ctypes.POINTER(ctypes.c_ulong))]
X = ctypes.CDLL(ctypes.util.find_library("X11")); F = ctypes.CDLL(ctypes.util.find_library("Xfixes"))
X.XOpenDisplay.restype = ctypes.c_void_p; F.XFixesGetCursorImage.restype = ctypes.POINTER(Img); F.XFixesGetCursorImage.argtypes = [ctypes.c_void_p]
env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8", SHELL="/bin/sh")
home = ROOT / ".harness-work" / "dialogpointer"; shutil.rmtree(home, ignore_errors=True); (home / "config").mkdir(parents=True)
env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"))
xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
def shape():
    d = X.XOpenDisplay(DISPLAY.encode()); i = F.XFixesGetCursorImage(d).contents
    h = hashlib.sha1(bytes(ctypes.string_at(i.pixels, i.width * i.height * ctypes.sizeof(ctypes.c_ulong)))).hexdigest()[:8]
    r = f"{i.width}x{i.height} hot {i.xhot},{i.yhot} {h}"; X.XCloseDisplay(d); return r
def x(*a): subprocess.run([xdo] + list(a), env=env); time.sleep(0.7)
def run(args, steps):
    p = subprocess.Popen([APP] + args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(3)
        wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True).stdout.split()[-1]
        x("windowfocus", "--sync", wid)
        return steps(wid)
    finally:
        p.terminate(); p.wait()
def wiggle(wid):
    x("mousemove", "--window", wid, "310", "210"); x("mousemove", "--window", wid, "300", "200")
def plain(wid):
    wiggle(wid); text = shape()
    x("key", "ctrl+shift+r"); wiggle(wid)
    return text, shape()
def picker(wid):
    wiggle(wid); return shape()
try:
    text, rename = run([], plain)
    pick = run(["--try-folder-picker"], picker)
    keys = sshd.user_keys()[0]; sshd.host_keys(); server = sshd.Server([])
    try:
        (home / ".ssh").mkdir(); (home / "config" / "puritty").mkdir(exist_ok=True)
        pub = " ".join((sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2])
        (home / ".ssh" / "known_hosts").write_text(f"[127.0.0.1]:{server.port} {pub}\n")
        (home / "config" / "puritty" / "config.toml").write_text(f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{keys["ecdsa521"]}"\nclient = "built-in"\n')
        env.pop("SSH_AUTH_SOCK", None); env["PURITTY_SHOT"] = str(home / "ssh.ppm")
        ssh = run(["--host", "test"], picker)
    finally:
        server.stop()
finally:
    xvfb.terminate(); xvfb.wait()
fails = [f"{what}: the pointer is the terminal's text pointer ({text})" for what, got in [("the rename box", rename), ("the folder picker", pick), ("the ssh question", ssh)] if got == text]
for f in fails:
    print("FAIL", f)
print(f"{3 - len(fails)} of 3 dialogs show the arrow (text {text}; rename {rename}; picker {pick}; ssh {ssh})")
sys.exit(1 if fails else 0)
