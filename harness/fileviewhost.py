#!/usr/bin/env python3
"""The file view on a real host (docs/sftp.md FT57): puritty's own ssh to
a local sshd with SFTP, on Xvfb, driven with xdotool. Ctrl+Shift+E opens
the tab's file view; on the host's side a file is renamed (F2), a folder
with folders in it deleted (F8), a folder made (F7); on this computer's
side the same. What the two folders then hold is printed and checked, and
each step's picture written to .harness-work/fileviewhost/ to look at.

The host's pane opens at the folder the tab's shell names by OSC 7, a
folder of the harness's own, and the computer's at the harness's HOME, so
nothing outside them is touched.

    harness/fileviewhost.py      (from puritty's devbox, after app/build.sh)
"""
import getpass, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "packages" / "ssh" / "tests"))
import pixels  # noqa: E402
import sshd  # noqa: E402
from PIL import Image  # noqa: E402

APP = ROOT / "app" / "puritty"
OUT = ROOT / ".harness-work" / "fileviewhost"
DISPLAY = ":79"


def toml_text(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def tree(top):
    lines = []
    for p in sorted(top.rglob("*")):
        rel = p.relative_to(top)
        lines.append(f"  {rel}/" if p.is_dir() else f"  {rel}")
    return lines


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    home = OUT / "home"
    there = OUT / "host"
    # this computer's side
    (home / "local dir" / "deeper").mkdir(parents=True)
    (home / "local dir" / "deeper" / "x.txt").write_text("x\n")
    (home / "notes.txt").write_text("notes\n")
    (home / "keep.txt").write_text("keep\n")
    # the host's
    (there / "gone dir" / "sub").mkdir(parents=True)
    (there / "gone dir" / "a.txt").write_text("a\n")
    (there / "gone dir" / "sub" / "b.txt").write_text("b\n")
    (there / "old name.txt").write_text("old\n")
    (there / "index.html").write_text("<p>\n")
    (there / "stays").mkdir()

    xdo = subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"],
                         capture_output=True, text=True, check=True).stdout.split()
    xdo = [l for l in xdo if not l.endswith("-man")][0] + "/bin/xdotool"
    keys = sshd.user_keys()[0]
    server = sshd.Server(["Subsystem sftp /usr/lib/openssh/sftp-server"])
    kh = home / ".ssh" / "known_hosts"
    kh.parent.mkdir(parents=True)
    pub = (sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2]
    kh.write_text(f"[127.0.0.1]:{server.port} {' '.join(pub)}\n")
    shot = OUT / "shot.ppm"
    osc7 = f'printf "\\033]7;file://%s%s\\007" "$(hostname)" "{str(there).replace(" ", "%20")}"'
    (home / "config" / "puritty").mkdir(parents=True)
    (home / "config" / "puritty" / "config.toml").write_text(
        "[window]\ncolumns = 150\nrows = 42\n\n"
        f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{keys["ed"]}"\nclient = "built-in"\n'
        f"command = {toml_text(f'sh -c {chr(39)}{osc7}; exec sh{chr(39)}')}\n"
        "\n[debug]\nlog = true\n")
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96",
               LANG="C.UTF-8", HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh",
               USER=getpass.getuser())
    env.pop("SSH_AUTH_SOCK", None)
    env.pop("LC_ALL", None)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    def press(*ks):
        subprocess.run([xdo, "key", "--delay", "80"] + list(ks), env=env)
        time.sleep(0.7)

    def typ(t):
        subprocess.run([xdo, "type", "--delay", "30", t], env=env)
        time.sleep(0.5)

    def save(name, wait=0.6):
        time.sleep(wait)
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                print("shot", name)
                return
            except OSError:
                time.sleep(0.2)
        raise SystemExit(f"no picture for {name}")

    p = subprocess.Popen([str(APP), "--host", "test"], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([xdo, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        save("00-terminal")
        press("ctrl+shift+e")
        save("01-opened", 1.5)
        # the host's side: a rename
        typ("old")
        press("F2")
        save("02-rename-box")
        press("ctrl+a")
        typ("new name.txt")
        press("Return")
        save("03-renamed", 1.0)
        # a folder with what it holds deleted
        press("Escape")
        typ("gone")
        press("F8")
        save("04-delete-box")
        press("Return")
        save("05-deleted", 1.5)
        # a folder made
        press("Escape", "F7")
        typ("made here")
        press("Return")
        save("06-made", 1.0)
        # this computer's side: the same three
        press("Tab")
        save("07-local")
        typ("notes")
        press("F2", "ctrl+a")
        typ("renamed notes.txt")
        press("Return")
        press("Escape")
        typ("local")
        press("F8", "Return")
        press("Escape", "F7")
        typ("made locally")
        press("Return")
        save("08-local-done", 1.0)
        # a copy: not yet, and said so
        press("Escape")
        typ("keep")
        press("F5", "Return")
        save("09-copy-not-yet", 1.0)
        # back to the terminal and again
        press("ctrl+shift+e")
        save("10-terminal")
        press("ctrl+shift+e")
        save("11-again")
    finally:
        p.terminate()
        p.wait()
        xvfb.terminate()
        xvfb.wait()
        server.stop()
    host = tree(there)
    local = [l for l in tree(home) if not l.strip().startswith(("config", ".ssh", ".local"))]
    print("the host's folder:")
    print("\n".join(host))
    print("this computer's:")
    print("\n".join(local))
    want_host = ["  index.html", "  made here/", "  new name.txt", "  stays/"]
    want_local = ["  keep.txt", "  made locally/", "  renamed notes.txt"]
    bad = []
    if host != want_host:
        bad.append(f"the host's folder should hold {want_host}")
    if local != want_local:
        bad.append(f"this computer's should hold {want_local}")
    err = (OUT / "err.txt").read_text()
    if err.strip():
        print("stderr:", err[:2000])
    print(f"pictures in {OUT}")
    if bad:
        raise SystemExit("fileviewhost.py: " + "; ".join(bad))
    print("ok")


if __name__ == "__main__":
    main()
