#!/usr/bin/env python3
"""A file's full path pasted into the file view (docs/sftp.md FT69), from
the X clipboard, on a local sshd with SFTP: the host's file copied here
(Ctrl+V, Enter, F5, Enter), this computer's, its path quoted, copied there,
a path that is nowhere changing nothing, and a path pasted over the one
Ctrl+L shows. With puritty's own ssh and OpenSSH's at once, each with an
Xvfb and a home of its own. Pictures in .harness-work/filepath/CLIENT/.

    harness/filepath.py            (from puritty's devbox, after app/build.sh)
"""
import getpass, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "packages" / "ssh" / "tests"))
import pixels  # noqa: E402
import sshd  # noqa: E402
from PIL import Image  # noqa: E402

APP = ROOT / "app" / "puritty"
OUT = ROOT / ".harness-work" / "filepath"


def run(client, display, server, key, fonts, xdo):
    out = OUT / client
    home, there = out / "home", out / "host"
    (home / "config" / "puritty").mkdir(parents=True)
    (home / ".ssh").mkdir()
    (home / "sub").mkdir()
    (home / "sub" / "up load.txt").write_text("up\n")
    (there / "deep" / "er").mkdir(parents=True)
    (there / "deep" / "er" / "down.txt").write_text("down\n")
    (there / "deep" / "er" / "other.txt").write_text("other\n")
    pub = (sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2]
    known = home / ".ssh" / "known_hosts"
    known.write_text(f"[127.0.0.1]:{server.port} {' '.join(pub)}\n")
    (home / "config" / "puritty" / "config.toml").write_text(
        "[window]\ncolumns = 120\nrows = 34\n\n"
        f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{key}"\nclient = "{client}"\ncommand = "sh"\n')
    shot = out / "shot.ppm"
    env = dict(os.environ, DISPLAY=display, FONTCONFIG_FILE=fonts, PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8", HOME=str(home),
               XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"), PURITTY_SHOT=str(shot), SHELL="/bin/sh", USER=getpass.getuser())
    env.pop("SSH_AUTH_SOCK", None)
    env.pop("LC_ALL", None)
    if client == "openssh":
        # OpenSSH reads the user's own ~/.ssh, not $HOME's (fileviewhost.py)
        (home / "bin").mkdir()
        conf = home / "ssh_config"
        conf.write_text(f"Host *\n    UserKnownHostsFile {known}\n    StrictHostKeyChecking yes\n    IdentitiesOnly yes\n")
        ssh = home / "bin" / "ssh"
        ssh.write_text(f'#!/bin/sh\nexec {shutil.which("ssh")} -F {conf} "$@"\n')
        ssh.chmod(0o755)
        env.update(PATH=f"{home / 'bin'}:{env['PATH']}", XDG_RUNTIME_DIR=tempfile.mkdtemp(prefix="fp-"))
    wrong = []

    def press(*ks):
        subprocess.run([xdo, "key", "--delay", "80", *ks], env=env)
        time.sleep(0.8)

    def clip(text):
        subprocess.run(["xclip", "-i", "-selection", "clipboard"], env=env, input=text, text=True)
        time.sleep(0.2)

    def save(name):
        for _ in range(10):
            try:
                return Image.open(shot).save(out / f"{name}.png")
            except OSError:
                time.sleep(0.2)
        wrong.append(f"{client}: no picture for {name}")

    def arrives(path, text, what):
        end = time.time() + 8
        while time.time() < end:
            if path.is_file() and path.read_text() == text:
                return
            time.sleep(0.1)
        wrong.append(f"{client}: {what}: no {path.name} in {path.parent}")

    xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1300x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    p = subprocess.Popen([str(APP), "--host", "test"], env=env, stdout=subprocess.DEVNULL, stderr=open(out / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([xdo, "windowfocus", "--sync", wid], env=env)
        press("ctrl+shift+e")
        time.sleep(1.5)
        # down: the host's file, its path as a shell prints it
        clip(f"{there}/deep/er/down.txt\n")
        press("ctrl+v")
        save("1-pasted")
        press("Return")
        save("2-found")
        press("F5", "Return")
        arrives(home / "down.txt", "down\n", "the host's file by its path")
        # a path that is nowhere: said, and nothing gone to
        clip(f"{there}/nope/none.txt")
        press("ctrl+v", "Return")
        save("3-nowhere")
        # over the path Ctrl+L shows, on this computer's side, quoted; up,
        # to the folder the host's side still shows
        press("Tab", "ctrl+l")
        save("4-selected")
        clip(f"'{home}/sub/up load.txt'")
        press("ctrl+v", "Return")
        save("5-local-found")
        press("F5", "Return")
        arrives(there / "deep" / "er" / "up load.txt", "up\n", "this computer's file by its path")
        if (home / "other.txt").exists():
            wrong.append(f"{client}: a file not asked for was copied")
    finally:
        p.terminate()
        p.wait()
        xvfb.terminate()
        xvfb.wait()
    return wrong


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    xdo = subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"],
                         capture_output=True, text=True, check=True).stdout.split()
    xdo = [l for l in xdo if not l.endswith("-man")][0] + "/bin/xdotool"
    key = sshd.user_keys()[0]["ed"]
    fonts = str(pixels.write_fonts_conf())
    server = sshd.Server(["Subsystem sftp /usr/lib/openssh/sftp-server"])
    try:
        with ThreadPoolExecutor() as pool:
            cases = [pool.submit(run, c, d, server, key, fonts, xdo) for c, d in [("built-in", ":70"), ("openssh", ":71")]]
            wrong = [w for c in cases for w in c.result()]
    finally:
        server.stop()
    for w in wrong:
        print("FAIL", w)
    print(f"{4 - len([w for w in wrong if 'by its path' in w])} of 4 copies arrived; pictures in {OUT}")
    sys.exit(1 if wrong else 0)


main()
