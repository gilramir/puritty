#!/usr/bin/env python3
"""The file view loses and overwrites nothing (docs/sftp.md FT60): on Xvfb,
puritty's own ssh to a local sshd, the host's character set EUC-KR.

- `move`: F6 both ways. A name that can't be sent stays; a folder holding
  a link to a folder, which is not copied, stays whole; a link to a folder
  that was itself chosen is copied and stays, and what it leads to is
  untouched; whole folders, an empty one among them, go.
- `late`: a file added to a folder while its move asks stays, and the rest
  of the folder goes.
- `same`: two names that become one name on the host: one is copied, the
  other refused, and both are still here.
- `rename`: a name that is taken on the host is refused, both files kept.
- `evil`: a server whose READDIR names lead out of the folder chosen
  (filesafe/evil-sftp.py) writes nothing outside it.

Every case prints what is wrong; the pictures are in .harness-work/filesafe/.

    harness/filesafe.py [CASE...]     (from puritty's devbox, after app/build.sh)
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
from fileviewhost import toml_text  # noqa: E402

APP = ROOT / "app" / "puritty"
WORK = ROOT / ".harness-work" / "filesafe"
DISPLAY = ":76"


class Window:
    """puritty on the case's host, its file view open."""

    def __init__(self, name, subsystem, at):
        self.dir = WORK / name
        self.home, self.there = self.dir / "home", self.dir / "host"
        self.shot = self.dir / "shot.ppm"
        self.server = sshd.Server([f"Subsystem sftp {subsystem}"])
        keys = sshd.user_keys()[0]
        kh = self.home / ".ssh" / "known_hosts"
        kh.parent.mkdir(parents=True, exist_ok=True)
        pub = (sshd.WORK / "keys" / "ssh_host_ed25519_key.pub").read_text().split()[:2]
        kh.write_text(f"[127.0.0.1]:{self.server.port} {' '.join(pub)}\n")
        osc7 = f'printf "\\033]7;file://%s%s\\007" "$(hostname)" "{at}"'
        (self.home / "config" / "puritty").mkdir(parents=True, exist_ok=True)
        (self.home / "config" / "puritty" / "config.toml").write_text(
            "[window]\ncolumns = 130\nrows = 36\n\n"
            f'[hosts.test]\nhost = "127.0.0.1"\nport = {self.server.port}\nuser = "{getpass.getuser()}"\nidentity = "{keys["ed"]}"\nclient = "built-in"\n'
            f"charset = \"euc-kr\"\ncommand = {toml_text(f'sh -c {chr(39)}{osc7}; exec sh{chr(39)}')}\n\n[debug]\nlog = true\n")
        self.env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96",
                        LANG="C.UTF-8", HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / "config"), PURITTY_SHOT=str(self.shot),
                        SHELL="/bin/sh", USER=getpass.getuser())
        for k in ("SSH_AUTH_SOCK", "LC_ALL"):
            self.env.pop(k, None)
        self.p = subprocess.Popen([str(APP), "--host", "test"], env=self.env, stdout=subprocess.DEVNULL, stderr=open(self.dir / "err.txt", "w"))
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=self.env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=self.env)
        self.press("ctrl+shift+e")
        time.sleep(1.5)

    def press(self, *ks):
        subprocess.run([hosts.XDO, "key", "--delay", "80", *ks], env=self.env)
        time.sleep(0.6)

    def find(self, text):
        """The row filtered to, whatever was filtered before."""
        self.press("Escape")
        self.press("Escape")
        subprocess.run([hosts.XDO, "type", "--delay", "30", text], env=self.env)
        time.sleep(0.5)

    def act(self, text, key, wait=2.0):
        self.find(text)
        self.press(key)
        self.press("Return")
        time.sleep(wait)
        self.save(f"{text}-{key}")

    def save(self, name):
        for _ in range(10):
            try:
                Image.open(self.shot).save(self.dir / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)

    def stop(self):
        self.p.terminate()
        self.p.wait()
        self.server.stop()


def put(path, text="x\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def fresh(name):
    d = WORK / name
    shutil.rmtree(d, ignore_errors=True)
    (d / "home").mkdir(parents=True)
    (d / "host").mkdir()
    return d / "home", d / "host"


SFTP = "/usr/lib/openssh/sftp-server"


def case_move(bad):
    home, there = fresh("move")
    put(home / "aa😀.txt", "only here\n")
    put(home / "bb/in.txt")
    put(home / "target/kept.txt")
    (home / "bb/lnk").symlink_to("../target")
    put(home / "cc/deep/in.txt")
    (home / "cc/empty").mkdir()
    (home / "dd").symlink_to("target")
    put(there / "ee/in.txt")
    put(there / "rtarget/kept.txt")
    (there / "ee/lnk").symlink_to("../rtarget")
    put(there / "ff/deep/in.txt")
    (there / "ff/empty").mkdir()
    (there / "gg").symlink_to("rtarget")
    w = Window("move", SFTP, there)
    try:
        w.press("Tab")
        for n in ["aa", "bb", "cc", "dd"]:
            w.act(n, "F6")
        w.press("Tab")
        for n in ["ee", "ff", "gg"]:
            w.act(n, "F6")
    finally:
        w.stop()
    bad(not (home / "aa😀.txt").exists(), "a file that could not be sent was deleted")
    bad(not (home / "bb/lnk").is_symlink(), "a link that was not copied was deleted")
    bad(not (there / "bb/in.txt").exists(), "bb/in.txt was not copied")
    bad((home / "cc").exists() or not (there / "cc/deep/in.txt").exists() or not (there / "cc/empty").is_dir(), "cc was not moved whole")
    bad(not (home / "dd").is_symlink() or not (home / "target/kept.txt").exists(), "a chosen link to a folder, or its target, was lost")
    bad(not (there / "ee/lnk").is_symlink(), "the host's link that was not copied was deleted")
    bad(not (there / "rtarget/kept.txt").exists(), "what the host's link leads to was deleted")
    bad((there / "ff").exists() or not (home / "ff/deep/in.txt").exists() or not (home / "ff/empty").is_dir(), "ff was not moved whole")
    bad(not (there / "gg").is_symlink(), "the host's chosen link to a folder was deleted")


def case_late(bad):
    home, there = fresh("late")
    for side, other in ((home, there), (there, home)):
        n = "up" if side is home else "down"
        put(side / n / "in.txt", "new\n")
        put(other / n / "in.txt", "old\n")
    w = Window("late", SFTP, there)
    try:
        for n, side in (("down", there), ("up", home)):
            # its conflict question waits; a file comes meanwhile
            w.act(n, "F6")
            put(side / n / "late.txt", "late\n")
            w.press("r")
            time.sleep(2)
            w.save(n + "-replaced")
            w.press("Tab")
    finally:
        w.stop()
    for n, side, other in (("down", there, home), ("up", home, there)):
        bad(not (side / n / "late.txt").exists(), f"{n}: a file added during the move was deleted")
        bad((other / n / "in.txt").read_text() != "new\n", f"{n}: the file was not moved")
        bad((side / n / "in.txt").exists(), f"{n}: the file moved is still where it came from")


def case_same(bad):
    home, there = fresh("same")
    # two names that are no EUC-KR, so both read as the same text
    names = [b"zz\xff.txt", b"zz\xfe.txt"]
    for i, n in enumerate(names):
        with open(os.path.join(os.fsencode(there), n), "w") as f:
            f.write(f"file {i}\n")
    w = Window("same", SFTP, there)
    try:
        w.find("zz")
        w.press("ctrl+a")
        w.press("F6")
        w.press("Return")
        time.sleep(2)
        w.save("moved")
    finally:
        w.stop()
    kept = []
    for d in (home, there):
        kept += [p.read_text() for p in d.iterdir() if p.is_file() and b"zz" in os.fsencode(p.name)]
    bad(not {"file 0\n", "file 1\n"} <= set(kept), f"one of two files of one name was lost: {kept}")


def case_rename(bad):
    home, there = fresh("rename")
    put(there / "one.txt", "one\n")
    put(there / "two.txt", "two\n")
    put(there / "three.txt", "three\n")
    w = Window("rename", SFTP, there)
    try:
        for old, new in (("one", "two.txt"), ("three", "four.txt")):
            w.find(old)
            w.press("F2")
            w.press("ctrl+a")
            subprocess.run([hosts.XDO, "type", "--delay", "30", new], env=w.env)
            w.press("Return")
            time.sleep(1.5)
            w.save(old)
            w.press("Escape")
    finally:
        w.stop()
    got = {p.name: p.read_text() for p in there.iterdir()}
    bad(got != {"one.txt": "one\n", "two.txt": "two\n", "four.txt": "three\n"}, f"the host holds {got}")


def case_evil(bad):
    home, there = fresh("evil")
    out = Path("/tmp/puritty-escaped.txt")
    out.unlink(missing_ok=True)
    w = Window("evil", ROOT / "harness/filesafe/evil-sftp.py", "/evil")
    try:
        w.act("trap", "F5", 3)
    finally:
        w.stop()
    got = sorted(str(p.relative_to(home.parent)) for p in home.parent.rglob("*") if "escaped" in p.name or b"nul" in os.fsencode(p.name))
    bad(bool(got) or out.exists(), f"written outside the folder, or under a name the host chose to mislead: {got}{', ' + str(out) if out.exists() else ''}")
    bad(not (home / "trap/honest.txt").exists(), "the honest file was not copied")
    out.unlink(missing_ok=True)


def main():
    cases = {"move": case_move, "late": case_late, "same": case_same, "rename": case_rename, "evil": case_evil}
    only = sys.argv[1:] or list(cases)
    hosts.XDO = hosts.xdotool()
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1400x900x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    fails = 0
    try:
        for name in only:
            wrong = []
            cases[name](lambda is_bad, why: wrong.append(why) if is_bad else None)
            print("ok  " if not wrong else "FAIL", name, flush=True)
            for why in wrong:
                print("      ", why, flush=True)
            fails += bool(wrong)
    finally:
        xvfb.terminate()
        xvfb.wait()
    print(f"{len(only) - fails} of {len(only)} cases pass")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
