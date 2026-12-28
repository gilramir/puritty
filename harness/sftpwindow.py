#!/usr/bin/env python3
"""`puritty sftp` (docs/sftp.md FT67): a window opened for a host's files,
to a local sshd. Each case has an Xvfb and a home of its own, and they run
at once:

- built-in   `puritty sftp test`, puritty's own ssh: the file view shown
             once it has connected; Ctrl+Shift+W closes it alone, and the
             ssh tab stays
- openssh    the same with OpenSSH's ssh, whose host key is not known: no
             file view while ssh asks, and one once it is answered
- list       `puritty sftp`: the host list, and Enter on its host
- beside     an ssh window, Ctrl+Shift+E for its host's files: the view's ×
             closes it alone (FT68)
- menu       `puritty terminal`, a local shell though `start = "hosts"`:
             Open SFTP… in its menu starts `puritty sftp`

Pictures in .harness-work/sftpwindow/CASE/.

    harness/sftpwindow.py [CASE...]   (from puritty's devbox, after app/build.sh)
"""
import getpass, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "packages" / "ssh" / "tests"))
import hosts  # noqa: E402
import pixels  # noqa: E402
import sshd  # noqa: E402
from PIL import Image  # noqa: E402

APP = ROOT / "app" / "puritty"
OUT = ROOT / ".harness-work" / "sftpwindow"
CASES = ["built-in", "openssh", "list", "menu", "beside"]


class Case:
    def __init__(self, name, server, key, fonts, xdo):
        self.name, self.xdo, self.wrong, self.wid = name, xdo, [], None
        self.out = OUT / name
        self.home = home = self.out / "home"
        (home / "config" / "puritty").mkdir(parents=True)
        (home / ".ssh").mkdir()
        (home / "here.txt").write_text("here\n")
        client = "openssh" if name == "openssh" else "built-in"
        pub = (sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2]
        known = home / ".ssh" / "known_hosts"
        known.write_text("" if client == "openssh" else f"[127.0.0.1]:{server.port} {' '.join(pub)}\n")
        (home / "config" / "puritty" / "config.toml").write_text(
            ("start = \"hosts\"\n\n" if name == "menu" else "") +
            "[window]\ncolumns = 120\nrows = 34\n\n"
            f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{key}"\nclient = "{client}"\n'
            "command = \"sh\"\n\n[debug]\nlog = true\n")
        self.display = f":{90 + CASES.index(name)}"
        self.shot = self.out / "shot.ppm"
        self.env = env = dict(os.environ, DISPLAY=self.display, FONTCONFIG_FILE=fonts, PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
                              HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"),
                              PURITTY_SHOT=str(self.shot), SHELL="/bin/sh", USER=getpass.getuser())
        env.pop("SSH_AUTH_SOCK", None)
        env.pop("LC_ALL", None)
        self.runtime = None
        if client == "openssh":
            # OpenSSH reads the user's own ~/.ssh, not $HOME's: a wrapper
            # first on PATH gives it a config of the harness's
            (home / "bin").mkdir()
            conf = home / "ssh_config"
            conf.write_text(f"Host *\n    UserKnownHostsFile {known}\n    GlobalKnownHostsFile /dev/null\n    StrictHostKeyChecking ask\n    IdentitiesOnly yes\n")
            (home / "bin" / "ssh").write_text(f'#!/bin/sh\nexec {shutil.which("ssh")} -F {conf} "$@"\n')
            (home / "bin" / "ssh").chmod(0o755)
            self.runtime = tempfile.mkdtemp(prefix="sftpw-")
            env.update(PATH=f"{home / 'bin'}:{env['PATH']}", XDG_RUNTIME_DIR=self.runtime)

    def need(self, ok, why):
        print("ok  " if ok else "FAIL", f"{self.name}: {why}", flush=True)
        if not ok:
            self.wrong.append(why)

    def do(self, *args):
        return subprocess.run([self.xdo, *args], env=self.env, capture_output=True, text=True, timeout=20).stdout

    def windows(self):
        return self.do("search", "--onlyvisible", "--class", "puritty").split()

    def until(self, f, seconds=12):
        end = time.time() + seconds
        while time.time() < end:
            if f():
                return True
            time.sleep(0.2)
        return False

    def start(self, *args):
        self.p = subprocess.Popen([str(APP), *args], env=self.env, stdout=subprocess.DEVNULL, stderr=open(self.out / "err.txt", "w"))
        self.until(self.windows)
        self.focus(self.windows()[0])

    def focus(self, wid):
        self.wid = wid
        self.do("windowfocus", "--sync", wid)
        time.sleep(0.5)

    def logged(self, words):
        return sum(f.read_text(errors="replace").count(words) for f in (self.home / "state" / "puritty" / "logs").glob("*.log"))

    def save(self, name):
        time.sleep(0.8)
        for _ in range(10):
            try:
                im = Image.open(self.shot).convert("RGB")
                im.save(self.out / f"{name}.png")
                return im
            except OSError:
                time.sleep(0.2)
        raise SystemExit(f"{self.name}: no picture for {name}")

    def click(self, x, y, button=1, ctrl=False):
        self.do("mousemove", "--window", self.wid, str(x), str(y))
        time.sleep(0.4)
        if ctrl:
            self.do("keydown", "ctrl")
        self.do("click", str(button))
        if ctrl:
            self.do("keyup", "ctrl")
        time.sleep(0.6)

    def run(self):
        xvfb = subprocess.Popen(["Xvfb", self.display, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.p = None
        time.sleep(0.5)
        try:
            getattr(self, self.name.replace("-", "_"))()
        except Exception as e:
            self.need(False, f"{type(e).__name__}: {e}")
        finally:
            if self.p and self.p.poll() is None:
                self.p.terminate()
                self.p.wait()
            # a window the menu started, if any, ends with its display
            xvfb.terminate()
            xvfb.wait()
            if self.runtime:
                shutil.rmtree(self.runtime, ignore_errors=True)
        return self.wrong

    def close_by_x(self, im):
        """The × is found where it is drawn: its circle turns red under
        the pointer, which is moved along the view's top right."""
        w = im.size[0]
        self.do("mousemove", "--window", self.wid, str(w - 30), "30")
        hot = self.save("02-over-close")
        r, g, b = hot.getpixel((w - 30, 22))
        self.need(r > 150 and r > 1.5 * g, f"the × is lit under the pointer ({r}, {g}, {b})")
        self.click(w - 30, 30)
        self.need(self.until(lambda: self.logged("the file view closed") == 1, 4), "a click on the × closes the file view")
        self.need(self.p.poll() is None, "the window and its ssh tab stay")
        self.save("03-closed")

    def beside(self):
        self.start("--host", "test")
        time.sleep(2)
        self.do("key", "--window", self.wid, "ctrl+shift+e")
        self.need(self.until(lambda: self.logged("the file view opened") == 1), "Ctrl+Shift+E opens the file view")
        self.close_by_x(self.save("01-files"))

    def close_files(self):
        """A window opened for the files has no × in the view, which was
        taken for the window's own (FT68); Ctrl+Shift+W closes the file tab
        alone."""
        w = Image.open(self.shot).size[0]
        self.click(w - 30, 30)
        self.need(self.logged("the file view closed") == 0, "there is no × to press")
        self.do("key", "--window", self.wid, "ctrl+shift+w")
        self.need(self.until(lambda: self.logged("the file view closed") == 1, 4), "Ctrl+Shift+W closes the file view")
        self.need(self.p.poll() is None, "the window and its ssh tab stay")
        self.save("03-closed")

    def built_in(self):
        self.start("sftp", "test")
        self.need(self.until(lambda: self.logged("the file view opened") == 1), "the file view opens by itself")
        self.save("01-files")
        self.close_files()

    def openssh(self):
        self.start("sftp", "test")
        time.sleep(2)
        self.save("00-asked")
        self.need(self.logged("the file view opened") == 0, "no file view while ssh asks about the host's key")
        self.do("type", "yes")
        self.do("key", "Return")
        self.need(self.until(lambda: self.logged("the file view opened") == 1), "the file view opens once ssh has logged in")
        self.save("01-files")
        self.close_files()

    def list(self):
        self.start("sftp")
        title = self.do("getwindowname", self.wid).strip()
        self.need("SFTP" in title, f"the host list says it is for SFTP ({title})")
        self.save("00-list")
        # from the quick-connect field past New connection and Local shell
        self.do("key", "--delay", "150", "Down", "Down", "Down")
        self.save("00-list-host")
        self.do("key", "Return")
        self.need(self.until(lambda: self.logged("the file view opened") == 1), "the host chosen opens with its files")
        self.save("01-files")

    def menu(self):
        # as the terminal's icon starts it (docs/windows.md WS42)
        self.start("terminal")
        title = self.do("getwindowname", self.wid).strip()
        self.need("hosts" not in title, f"puritty terminal is a local shell where start is the host list ({title})")
        self.click(200, 100, 3, ctrl=True)
        self.save("00-menu")
        self.do("key", "--delay", "150", "Down", "Down", "Return")
        self.need(self.until(lambda: len(self.windows()) == 2), "Open SFTP… starts a window")
        titles = [self.do("getwindowname", w).strip() for w in self.windows()]
        self.need(any("SFTP" in t for t in titles), f"it is the host list for SFTP ({titles})")


def main():
    names = sys.argv[1:] or CASES
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    key = sshd.user_keys()[0]["ed"]
    server = sshd.Server(["Subsystem sftp /usr/lib/openssh/sftp-server"])
    try:
        fonts, xdo = str(pixels.write_fonts_conf()), hosts.xdotool()
        cases = [Case(n, server, key, fonts, xdo) for n in names]
        with ThreadPoolExecutor(len(cases)) as pool:
            wrong = sum(pool.map(Case.run, cases), [])
    finally:
        server.stop()
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
