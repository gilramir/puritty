#!/usr/bin/env python3
"""A file tab opened again with its ssh tab (docs/sftp.md FT64): puritty's
own ssh to a local sshd, `[tabs] restore = true`. The file view opened,
the window closed by its close button (poke.c, Xvfb having no window
manager), the saved window held to `files = true`, and a plain `puritty`
started again: its ssh tab connects, and its file tab is in the bar, the
ssh tab shown. Pictures in .harness-work/filerestore/.

    harness/filerestore.py            (from puritty's devbox, after app/build.sh)
    harness/filerestore.py --terminal  started again as `puritty terminal`,
                                      as its icon does (docs/windows.md WS42)
"""
import getpass, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "packages" / "ssh" / "tests"))
import hosts  # noqa: E402
import pixels  # noqa: E402
import sshd  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "filerestore"
DISPLAY = ":81"


def toml_text(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    there = OUT / "host"
    there.mkdir(parents=True)
    (there / "on the host.txt").write_text("x\n")
    keys = sshd.user_keys()[0]
    server = sshd.Server(["Subsystem sftp /usr/lib/openssh/sftp-server"])
    kh = home / ".ssh" / "known_hosts"
    kh.parent.mkdir(parents=True)
    pub = (sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2]
    kh.write_text(f"[127.0.0.1]:{server.port} {' '.join(pub)}\n")
    osc7 = f'printf "\\033]7;file://%s%s\\007" "$(hostname)" "{there}"'
    (home / "config" / "puritty").mkdir(parents=True)
    (home / "config" / "puritty" / "config.toml").write_text(
        "[window]\ncolumns = 120\nrows = 34\n\n[tabs]\nrestore = true\n\n"
        f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{keys["ed"]}"\nclient = "built-in"\n'
        f"command = {toml_text(f'sh -c {chr(39)}{osc7}; exec sh{chr(39)}')}\n\n[debug]\nlog = true\n")
    shot = OUT / "shot.ppm"
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96",
               LANG="C.UTF-8", HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"),
               PURITTY_SHOT=str(shot), SHELL="/bin/sh", USER=getpass.getuser())
    env.pop("SSH_AUTH_SOCK", None)
    env.pop("LC_ALL", None)
    xdo = hosts.xdotool()
    poke = OUT / "poke"
    flags = subprocess.run(["pkg-config", "--cflags", "--libs", "xcb"], capture_output=True, text=True, check=True).stdout.split()
    subprocess.run(["cc", "-O2", "-o", str(poke), str(ROOT / "probes/geng/x11/poke.c"), *flags], check=True)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    wrong = []

    def need(ok, why):
        print("ok  " if ok else "FAIL", why, flush=True)
        if not ok:
            wrong.append(why)

    def press(*ks):
        subprocess.run([xdo, "key", "--delay", "80", *ks], env=env)
        time.sleep(0.8)

    def save(name, wait=0.8):
        time.sleep(wait)
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)

    def window():
        w = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([xdo, "windowfocus", "--sync", w], env=env)
        time.sleep(0.5)
        return w

    def opened():
        return sum(f.read_text(errors="replace").count("the file view opened") for f in (home / "state" / "puritty" / "logs").glob("*.log"))

    p = None
    try:
        p = subprocess.Popen([str(ROOT / "app" / "puritty"), "--host", "test"], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err1.txt", "w"))
        time.sleep(4)
        wid = window()
        press("ctrl+shift+e")
        save("01-files", 1.5)
        press("ctrl+Prior")
        save("02-ssh-tab")
        title = subprocess.run([xdo, "getwindowname", wid], env=env, capture_output=True, text=True).stdout.strip()
        subprocess.run([str(poke), title, "close"], env=env, check=True)
        time.sleep(1)
        save("03-asked")
        # closing a tab of puritty's own ssh asks: yes
        press("Return")
        for _ in range(20):
            if p.poll() is not None:
                break
            time.sleep(0.5)
        need(p.poll() is not None, "the window closed")
        saved = "\n".join(f.read_text() for f in (home / "state" / "puritty" / "windows").glob("*") if f.is_file())
        need("files = true" in saved, "the saved window says its tab had its file view")
        print(saved)
        before = opened()
        p = subprocess.Popen([str(ROOT / "app" / "puritty"), *(["terminal"] if "--terminal" in sys.argv else [])], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err2.txt", "w"))
        time.sleep(6)
        window()
        save("04-restored", 1.0)
        need(opened() == before + 1, f"the file view opened again with its tab ({opened() - before})")
        press("ctrl+Next")
        save("05-file-tab", 1.0)
    finally:
        if p and p.poll() is None:
            p.terminate()
            p.wait()
        server.stop()
        xvfb.terminate()
        xvfb.wait()
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
