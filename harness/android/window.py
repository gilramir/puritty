#!/usr/bin/python3
"""puritty's window on Android, driven in an emulator (docs/android.md AN14).

    DEBUG=1 app/build-android.sh; harness/android/window.py [--serial emulator-5554]

A keyboard and a mouse are made with Android's `uinput`, so their keys have a
hardware's codes; the app connects to an sshd of its own on this machine's
loopback, and what it sent is read there. Three things are held: the bytes of
each key, plain and by kitty's protocol; the mouse's reports; and that a
screen after 120 scrolls and edits is what a whole redraw of it gives, within
4 parts in 255 a pixel. Then what is Android's own: sessions kept, files, windows
closed, a key brought in with its passphrase remembered, and fingers on a phone's screen. It needs an app built with DEBUG=1, whose files adb may write,
and it empties the emulator's puritty first. About five minutes, or the longer of its two parts with --only on two emulators.
"""
import argparse, getpass, io, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, zipfile
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "Android/Sdk"))
APP = "org.puritty.app"
DRAG = "org.puritty.drag"  # harness/android/drag, which build.sh there makes

# A chord by Linux's key numbers, and the bytes a shell gets.
KEYS = [("30", b"a"), ("42+30", b"A"), ("2", b"1"), ("42+2", b"!"), ("29+46", b"\x03"), ("29+57", b"\0"), ("15", b"\t"), ("42+15", b"\x1b[Z"),
        ("1", b"\x1b"), ("28", b"\r"), ("14", b"\x7f"), ("103", b"\x1b[A"), ("108", b"\x1b[B"), ("105", b"\x1b[D"), ("106", b"\x1b[C"),
        ("29+105", b"\x1b[1;5D"), ("56+45", b"\x1bx"), ("59", b"\x1bOP"), ("63", b"\x1b[15~"), ("88", b"\x1b[24~"), ("102", b"\x1b[H"),
        ("107", b"\x1b[F"), ("104", b"\x1b[5~"), ("109", b"\x1b[6~"), ("111", b"\x1b[3~"), ("110", b"\x1b[2~"), ("29+53", b"\x1f")]
KITTY = [("30", b"\x1b[97;;97u\x1b[97;1:3u"), ("42+30", b"\x1b[57441;2u\x1b[97:65;2;65u\x1b[97;2:3u\x1b[57441;1:3u"), ("1", b"\x1b[27u\x1b[27;1:3u"),
         ("100+30", b"\x1b[57449;3u\x1b[97;3u\x1b[97;3:3u\x1b[57449;1:3u"), ("71", b"\x1b[57406::55u\x1b[57406::55;1:3u")]

READ = r'''
import os,select,sys,termios,tty
old=termios.tcgetattr(0); tty.setraw(0); os.write(1,b"\x1b[2J\x1b[H"+bytes.fromhex(sys.argv[2])); f=open(sys.argv[1],"wb",0)
while select.select([0],[],[],float((sys.argv+[3])[3]))[0]: f.write(os.read(0,4096))
os.write(1,b"\x1b[?1003l\x1b[?1006l\x1b[<u\x1b[?1002l\x1b[?1004l\x1b[>4m"); termios.tcsetattr(0,0,old); open(sys.argv[1]+".over","w")
'''
SCROLLS = r'''
import random,sys,time
r=random.Random(int(sys.argv[1])); w=sys.stdout.write
for n in range(120):
    k=r.choice([1,1,2,3,7]); top=r.randint(1,20); bottom=r.randint(top+3,39)
    w(f"\x1b[{top};{bottom}r\x1b[{r.choice([top,bottom])};1H"+r.choice([f"\x1b[{k}S",f"\x1b[{k}T",f"\x1b[{k}L",f"\x1b[{k}M"]))
    w(f"\x1b[38;5;{r.randint(17,230)}m op {n} \u00e9 \ud55c \u2500\u253c "+chr(65+n%26)*r.randint(1,60)+"\x1b[0m"); sys.stdout.flush(); time.sleep(0.02)
w("\x1b[r\x1b[39;1H"); sys.stdout.flush(); open(sys.argv[2],"w"); time.sleep(8); open(sys.argv[2]+".over","w")
'''


class Between:
    """A way to the sshd that can be cut, refused, or gone silent, as a network is."""

    def __init__(self, to):
        self.to, self.silent, self.pairs, self.listening, self.port = to, [], [], None, 0
        self.up()

    def up(self):
        self.listening = socket.create_server(("127.0.0.1", self.port))
        self.port = self.listening.getsockname()[1]
        threading.Thread(target=self.accept, args=(self.listening,), daemon=True).start()

    def accept(self, listening):
        while True:
            try:
                a = listening.accept()[0]
            except OSError:
                return
            b = socket.create_connection(("127.0.0.1", self.to))
            self.pairs.append((a, b))
            for x, y in (a, b), (b, a):
                threading.Thread(target=self.carry, args=(x, y, (a, b)), daemon=True).start()

    def carry(self, x, y, pair):
        try:
            while data := x.recv(65536):
                while pair in self.silent:  # held, and nothing said, as in a tunnel
                    time.sleep(0.1)
                y.sendall(data)
        except OSError:
            pass
        for s in x, y:
            s.close()

    def cut(self, refuse):
        """Each connection reset, and with `refuse` no new one taken until `up`."""
        if refuse:
            self.listening.shutdown(socket.SHUT_RDWR)
            self.listening.close()
        for pair in self.pairs:
            for s in pair:
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        self.pairs = []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--serial", default="emulator-5554")
    ap.add_argument("--keep", action="store_true", help="keep the pictures")
    ap.add_argument("--only", choices=["window", "keys", "windows", "drops", "korean", "touch", "fonts", "pastes", "dragged", "menu", "trace"], help="one of the parts, which two emulators can run at once")
    ap.add_argument("--apk", default=ROOT / "app/puritty.apk", help="another build, to compare with")
    args = ap.parse_args()
    adb = [str(SDK / "platform-tools/adb"), "-s", args.serial]
    work = Path(tempfile.mkdtemp(prefix="pw"))
    work.chmod(0o700)
    failures = []

    def shell(*words, **more):
        return subprocess.run([*adb, "shell", *words], check=True, capture_output=True, text=True, **more).stdout

    def held(name, ok, said=""):
        print(f"[{'  ok  ' if ok else ' FAIL '}] {name}" + ("" if ok else f"  {said}"), flush=True)
        if not ok:
            failures.append(name)

    def until(path, seconds=25):
        end = time.time() + seconds
        while not Path(path).exists():
            if time.time() > end:
                shot().save(work / "stuck.png")
                raise SystemExit(f"{path} was not made; the screen is {work}/stuck.png")
            time.sleep(0.1)

    def shot():
        return Image.open(io.BytesIO(subprocess.run([*adb, "exec-out", "screencap", "-p"], check=True, capture_output=True).stdout)).convert("RGB")

    def still():
        """The screen once Android's own animations are over: two pictures the same."""
        was = shot()
        for _ in range(10):
            time.sleep(0.3)
            now = shot()
            if ImageChops.difference(was, now).getbbox() is None:
                return now
            was = now
        return was

    def command(text):
        shell("input", "text", text.replace(" ", "%s"))
        time.sleep(0.5)  # all at once, Enter would overtake what an input method still has
        shell("input", "keyevent", "66")

    def connect(mark, asked=False, trust=lambda: shell("input", "text", "o")):
        command(f"{getpass.getuser()}@10.0.2.2:{port}")
        time.sleep(3)
        trust()  # the host's key, for this once
        time.sleep(2)
        if asked:
            held("Android asks of notifications", tap("Allow"))
            time.sleep(1)
            held("and one is shown", serviced() == (True, "An ssh session is open"), serviced())
        command(f"touch {work}/{mark}")
        until(work / mark)

    def tap(text, hold=False):
        """A button of Android's own, by its words."""
        end = time.time() + 10
        while time.time() < end:
            shell("uiautomator", "dump", "/data/local/tmp/ui.xml")
            at = re.search(rf'text="{text}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', shell("cat", "/data/local/tmp/ui.xml"), re.I)
            if at:
                a, b, c, d = map(int, at.groups())
                x, y = str((a + c) // 2), str((b + d) // 2)
                shell("input", *(["swipe", x, y, x, y, "900"] if hold else ["tap", x, y]))
                return True
        return False

    def serviced():
        """Whether Android keeps puritty as a foreground service, and its notification's title."""
        on = "isForeground=true" in shell("dumpsys", "activity", "services", APP)
        title = re.search(r"android\.title=String \(([^)]*ssh session[^)]*)\)", shell("dumpsys", "notification", "--noredact"))
        return on, title and title[1]

    def files(allowed):
        """Android's switch for all files, which its page sets; turned off, Android ends the app."""
        shell("appops", "set", "--uid", APP, "MANAGE_EXTERNAL_STORAGE", "allow" if allowed else "deny")

    def alike(a, b):
        """The same but for the emulator's own noise, and the status bar, whose clock moves on."""
        if a.height > 1500:
            a, b = (i.crop((0, 40, i.width, i.height)) for i in (a, b))
        return ImageChops.difference(a, b).point(lambda v: 255 if v > 4 else 0).getbbox() is None

    def devices(events):
        """One device's events at a time: each device keeps a clock of its own."""
        kind = 1 if events[0][0] == "k" else 2
        conf = [[(100, [1]), (101, list(range(1, 128)))], [(100, [1, 2]), (101, [272, 273, 274]), (102, [0, 1, 6, 8])]][kind - 1]
        out = [dict(id=kind, command="register", name="puritty test", vid=0x18D1, pid=0x100 + kind, bus="usb", configuration=[dict(type=t, data=d) for t, d in conf]),
               # Nothing sent first: Android 16 has the wait after what comes first, which would be a key held down.
               dict(id=kind, command="inject", events=[0, 0, 0]), dict(id=kind, command="delay", duration=1500)]
        for k, *v in events:
            steps = {"k": lambda: [(1, c, 1) for c in v] + [(1, c, 0) for c in reversed(v)], "move": lambda: [(2, 0, v[0], 2, 1, v[1])],
                     "button": lambda: [(1, v[0], v[1])], "wheel": lambda: [(2, 8, v[0])]}[k]()
            for s in steps:
                out += [dict(id=kind, command="inject", events=[*s, 0, 0, 0]), dict(id=kind, command="delay", duration=30)]
        out.append(dict(id=kind, command="delay", duration=500))
        p = subprocess.Popen([*adb, "shell", "uinput", "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
        p.stdin.write("\n".join(map(json.dumps, out)) + "\n")
        p.stdin.flush()
        time.sleep(sum(o.get("duration", 0) for o in out) / 1000 + 1.5)
        p.stdin.close()
        p.wait()

    def sent(name, modes, events):
        got = work / name
        command(f"python3 {work}/read.py {got} {modes.encode().hex() or '00'}")
        until(got)
        devices(events)
        until(f"{got}.over")
        return got.read_bytes()

    def traces():
        """A trace build's Send trace, by the notification of an open session, and that no other build has it (docs/android.md AN35)."""
        sent_to = work / "sent"
        sent_to.mkdir()
        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        connect("trace")
        (work / "where.sh").write_text(f"printf '\\033]7;file://%s{sent_to}\\033\\\\' $(hostname); echo persimmonpie\n")
        command(f"sh {work}/where.sh")
        time.sleep(1)
        records = "-trace" in re.search(r"versionName=(\S+)", shell("dumpsys", "package", APP))[1]
        offered = '"Send trace' in shell("dumpsys", "notification", "--noredact")
        held("Send trace is there in a trace build alone", offered == records, f"offered {offered}, a trace build {records}")
        if not records:
            return
        plain = still()
        for n in 1, 2:
            shell("cmd", "statusbar", "expand-notifications")
            time.sleep(1.5)
            shell("uiautomator", "dump", "/data/local/tmp/ui.xml")
            seen = shell("cat", "/data/local/tmp/ui.xml")
            title = re.search(r'text="An ssh session is open"[^>]*bounds="\[\d+,(\d+)\]', seen)
            arrows = [list(map(int, m)) for m in re.findall(r'content-desc="Expand"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', seen)]
            if "Send trace" not in seen and title and arrows:
                a, b, c, d = min(arrows, key=lambda m: abs((m[1] + m[3]) // 2 - int(title[1])))
                shell("input", "tap", str((a + c) // 2), str((b + d) // 2))
                time.sleep(1)
            held(f"its button, {n}", tap("Send trace…"))
            time.sleep(3)
            still().save(work / f"trace-asked-{n}.png")
            shell("input", "keyevent", "66")
            end = time.time() + 12
            while time.time() < end and len(list(sent_to.iterdir())) < 2 * n:
                time.sleep(0.5)
            time.sleep(1)
        got = sorted(p.name for p in sent_to.iterdir())
        held("the trace and a picture come, twice, each by its time", len(got) == 4 and all(re.fullmatch(r"puritty-trace-\d{8}-\d{6}\.(txt|png)", g) for g in got), got)
        words = [p.read_text() for p in sorted(sent_to.glob("*.txt"))]
        held("the trace is whole", all("opened 0." in w and "the trace is sent" in w for w in words) and len(words[-1]) > len(words[0]), [len(w) for w in words])
        pictures = [Image.open(p).convert("RGB") for p in sorted(sent_to.glob("*.png"))]
        box = (0, 80, plain.width, 300)
        held("the picture is the window's", pictures != [] and pictures[0].size[0] == plain.width and alike(pictures[0].crop(box), plain.crop(box)), [p.size for p in pictures])
        for p in sent_to.iterdir():
            shutil.copy(p, work)

    def menus():
        """puritty's menu by Ctrl held and the right button, at a shell and over a program that takes the mouse and the keys' details (docs/android.md AN35)."""
        def made(id, name, conf, steps):
            """A device whose steps are timed from its making: (seconds to wait, event)."""
            out = [dict(id=id, command="register", name=name, vid=0x18D1, pid=0x200 + id, bus="usb", configuration=[dict(type=t, data=d) for t, d in conf]),
                   dict(id=id, command="inject", events=[0, 0, 0]), dict(id=id, command="delay", duration=2000)]
            for wait, event in steps:
                out += [dict(id=id, command="delay", duration=max(1, int(wait * 1000))), dict(id=id, command="inject", events=[*event, 0, 0, 0])]
            out.append(dict(id=id, command="delay", duration=3000))
            p = subprocess.Popen([*adb, "shell", "uinput", "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
            p.stdin.write("\n".join(map(json.dumps, out)) + "\n")
            p.stdin.flush()
            return p

        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        connect("menu")
        claude = "\x1b[>5u\x1b[>4;2m\x1b[?1004h\x1b[?1002h\x1b[?1003h\x1b[?1006h"
        server = ["tmux", "-L", work.name, "-f", "/dev/null"]
        plain = {k: v for k, v in os.environ.items() if not k.startswith("TMUX")}
        for n, (where, modes) in enumerate([("at a shell's", ""), ("over Claude Code's modes", claude), ("over them under tmux -CC", claude)]):
            if n == 2:
                # Its panes are drawn another way than a shell (docs/android.md AN36).
                subprocess.run([*server, "new", "-d", "-s", "work", "sh"], env=plain, check=True)
                (work / "tmux.sh").write_text(f"LANG=C.UTF-8 exec tmux -L {work.name} -CC attach -t work\n")
                command(f"sh {work}/tmux.sh")
                time.sleep(3)
                shell("input", "keyevent", "66")  # start it: yes
                time.sleep(3)
            for hold in 0.3, 2.0:
                got = work / f"menu-{n}-{hold}"
                command(f"python3 {work}/read.py {got} {modes.encode().hex() or "00"} 12")
                until(got)
                time.sleep(0.5)
                was = still()
                both = [made(1, "puritty menu keys", [(100, [1]), (101, list(range(1, 128)))], [(0, [1, 29, 1]), (hold, [1, 29, 0])]),
                        made(2, "puritty menu mouse", [(100, [1, 2]), (101, [272, 273, 274]), (102, [0, 1, 6, 8])], [(0, [2, 0, 40, 2, 1, 40]), (0.1, [1, 273, 1]), (0.06, [1, 273, 0])])]
                time.sleep(2 + hold + 1.2)
                now = still()
                now.save(work / f"menu-{n}-{hold}.png")
                # The menu is a surface; the pointer, which comes as well, is a few hundred pixels.
                def changed(one):
                    return sum(1 for v in ImageChops.difference(was, one).convert("L").getdata() if v > 4)

                held(f"the menu {where}, Ctrl held {hold} s", changed(now) > 20000, f"{changed(now)} pixels changed")
                shell("input", "keyevent", "111")
                time.sleep(1)
                left = changed(still())
                held("and Esc leaves nothing of it", left < 6000, f"{left} pixels changed")
                for p in both:
                    p.stdin.close()
                    p.wait()
                until(f"{got}.over")
                time.sleep(1)
        # the lambda at the start of tmux's bar, tapped (docs/tmux.md TM185)
        was = still()
        shell("input", "tap", "37", "1446")
        time.sleep(1.2)
        now = still()
        now.save(work / "menu-lambda.png")
        held("the menu by a tap on the lambda of tmux's bar", changed(now) > 20000, f"{changed(now)} pixels changed")
        shell("input", "tap", "1800", "300")
        time.sleep(1)
        left = changed(still())
        held("and a tap elsewhere closes it", left < 6000, f"{left} pixels changed")
        # a window whose first line is as wide as it, read before its size (docs/tmux.md TM186)
        wide = int(subprocess.run([*server, "display", "-p", "-t", "work:0", "#{window_width}"], env=plain, capture_output=True, text=True).stdout)
        subprocess.run([*server, "new-window", "-d", "-t", "work:5", f"printf '%%%{wide - 1}s\\r \\rready> '; exec cat"], env=plain, check=True)
        time.sleep(1)
        subprocess.run([*server, "select-window", "-t", "work:5"], env=plain, check=True)
        time.sleep(1.5)
        now = still()
        now.save(work / "menu-wide.png")
        right = now.convert("L").crop((400, 50, now.width, 160))
        held("a new window's prompt is at the left", max(right.getdata()) - min(right.getdata()) < 30)
        # the menu's New tab is another session, and no window of tmux's (docs/tabs.md TB50)
        count = lambda: len(subprocess.run([*server, "list-windows", "-a"], env=plain, capture_output=True, text=True).stdout.splitlines())
        were = count()
        shell("input", "tap", "37", "1446")
        time.sleep(1.2)
        shell("input", "tap", "100", "1106")
        time.sleep(6)
        now = still()
        now.save(work / "menu-new-tab.png")
        held("New tab makes no window of tmux's", count() == were, f"{were}, then {count()}")
        bar = now.convert("RGB").crop((0, 1400, 600, 1480))
        held("and is a tab of puritty's", now.tobytes() != was.tobytes() and (0xFF, 0xAF, 0) in set(bar.getdata()))
        subprocess.run([*server, "kill-server"], env=plain)

    def keys():
        """A key brought in by Android's own page, and its passphrase remembered (docs/android.md AN17)."""
        mine = f"puritty-test-{os.getpid()}"
        there = f"/sdcard/Download/{mine}"
        secret = "correct horse 42"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", secret, "-C", "locked", "-f", work / "locked"], check=True)
        with open(work / "id.pub", "a") as f:
            f.write((work / "locked.pub").read_text())
        shell("mkdir", "-p", "/sdcard/Download")
        for name in "locked", "locked.pub", "id":
            subprocess.run([*adb, "push", work / name, f"{there}-{name}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def own(path):
            return subprocess.run([*adb, "exec-out", "run-as", APP, "cat", path], capture_output=True).stdout

        def opened():
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(3)

        def bring(name):
            """The row under New connection…, and the file on the page it opens."""
            devices([("k", 102), ("k", 108), ("k", 108), ("k", 28)])
            time.sleep(1)
            found = tap(f"{mine}-{name}")
            time.sleep(2.5)
            still().save(work / f"brought-{name}.png")
            return found

        opened()
        still().save(work / "hosts.png")
        if not bring("locked.pub"):
            still().save(work / "stuck.png")
            raise SystemExit(f"the file is not on the page that opened; the screen is {work}/stuck.png")
        held("a public key is not kept", b"No such" in subprocess.run([*adb, "shell", "run-as", APP, "ls", "files/.ssh"], capture_output=True).stderr or not shell("run-as", APP, "ls", "files/.ssh").strip())
        bring("locked")
        held("the first by ssh's own name", own("files/.ssh/id_ed25519") == (work / "locked").read_bytes())
        bring("id")
        held("the next by its file's", own(f"files/.ssh/{mine}-id") == (work / "id").read_bytes() and own("files/.ssh/id_ed25519") == (work / "locked").read_bytes())
        bring("id")
        held("and not twice", len(shell("run-as", APP, "ls", "files/.ssh").split()) == 2, shell("run-as", APP, "ls", "files/.ssh"))

        def login():
            command(f"{getpass.getuser()}@10.0.2.2:{port}")
            time.sleep(3)

        def ended():
            shell("am", "force-stop", APP)
            opened()

        # Remembered only once it has logged in; the key's host trusted for good, so that nothing else is asked.
        ended()
        login()
        shell("input", "text", "a")
        time.sleep(2)
        still().save(work / "passphrase.png")
        shell("input", "text", secret.replace(" ", "%s"))
        devices([("k", 15), ("k", 57)])
        still().save(work / "remember.png")
        devices([("k", 28)])
        time.sleep(2)
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        still().save(work / "logged.png")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        command(f"touch {work}/first")
        until(work / "first")
        held("logged in with the passphrase", True)
        files_ = shell("run-as", APP, "ls", "app_secrets").split()
        kept = own(f"app_secrets/{files_[0]}") if files_ else b""
        held("kept, and not as it is", len(files_) == 1 and len(kept) == 12 + len(secret) + 16 and secret.encode() not in kept, f"{files_} {kept}")
        ended()
        login()
        command(f"touch {work}/second")
        until(work / "second")
        held("the next login asks nothing", True)
        # Changed by a byte or two it is not given, and is asked for as if there were none.
        shell("am", "force-stop", APP)
        shell(f"printf AA | run-as {APP} dd of=app_secrets/{files_[0]} bs=1 seek=20 conv=notrunc")
        opened()
        login()
        still().save(work / "again.png")
        command(f"touch {work}/third")
        time.sleep(2)
        held("a damaged one is not given", not (work / "third").exists())
        said = [l for l in shell("logcat", "-d").splitlines() if "System.err" in l or "E puritty" in l or "FATAL" in l]
        held("nothing in the log of keys", not said, "\n".join(said[:8]))
        shell("pm", "clear", APP)

    def dragging(*extras):
        """The test's other app, in a small window over puritty's, and where that is."""
        shell("am", "force-stop", DRAG)
        shell("am", "start", "-W", "--windowingMode", "5", "-n", f"{DRAG}/.Drag", *(f"'{e}'" if n % 2 else e for n, e in enumerate(x for k, v in zip(extras[::2], extras[1::2]) for x in ("--es " + k, v))))
        time.sleep(1.5)

    def dragged():
        """Another app's files dragged onto puritty's window, and sent to the host (docs/android.md AN24)."""
        # A window beside another's, which a tablet has for the asking from its next start on.
        if shell("settings", "get", "global", "enable_freeform_support").strip() != "1":
            shell("settings", "put", "global", "enable_freeform_support", "1")
            subprocess.run([*adb, "reboot"], check=True)
            time.sleep(5)
            subprocess.run([*adb, "wait-for-device"], check=True)
            shell('while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 1; done')
            time.sleep(10)
        own, sent_to = "content://org.puritty.drag", work / "sent"
        sent_to.mkdir()

        def text(name):
            one = (name + "\n").encode()
            return (one * (300000 // len(one) + 1))[:300000]

        def drag(*uris, **more):
            dragging("uris", ",".join(uris), *(x for kv in more.items() for x in kv))
            wide, high = shot().size
            shell("uiautomator", "dump", "/data/local/tmp/ui.xml")
            a, b, c, d = map(int, re.search(r'text="DRAG"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', shell("cat", "/data/local/tmp/ui.xml")).groups())
            shell("input", "draganddrop", str((a + c) // 2), str((b + d) // 2), str(wide // 8), str(high // 4), "1200")

        def front():
            shell("am", "force-stop", DRAG)
            time.sleep(1)

        def arrived(seconds=12):
            """What came, once nothing more does."""
            end, was = time.time() + seconds, None
            while time.time() < end:
                now = {p.name: p.stat().st_size for p in sent_to.iterdir()}
                if now and now == was:
                    break
                was = now
                time.sleep(1)
            got = {p.name: p.read_bytes() for p in sent_to.iterdir()}
            for p in sent_to.iterdir():
                p.unlink()
            return got

        def copies():
            return shell(f"run-as {APP} sh -c 'find cache/dropped -type f 2>/dev/null || true'").split("\n")[:-1]

        def said(got):
            return {n: len(b) for n, b in got.items()}

        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        connect("dragged")
        shell("logcat", "-c")

        drag(f"{own}/plain/one.txt")
        front()
        time.sleep(2)
        still().save(work / "dragged-picker.png")
        shell("input", "keyevent", "111")
        time.sleep(1)
        held("a folder not known is asked for, and Esc sends nothing", arrived(3) == {})

        (work / "where.sh").write_text(f"printf '\\033]7;file://%s{sent_to}\\033\\\\' $(hostname)\n")
        command(f"sh {work}/where.sh")
        time.sleep(1)
        drag(f"{own}/plain/one.txt", f"{own}/plain/a%20%C3%A9%25.txt", type="text/plain")
        front()
        still().save(work / "dragged-asked.png")
        shell("input", "keyevent", "66")
        got = arrived()
        held("two files are sent as they are, by their names", got == {"one.txt": text("one.txt"), "a é%.txt": text("a é%.txt")}, said(got))

        drag(f"{own}/slow/slow.txt", type="application/x-arc-uri-list")
        time.sleep(7)
        front()
        shell("input", "keyevent", "66")
        got = arrived()
        held("one that comes slowly is waited for", got == {"slow.txt": text("slow.txt")}, said(got))

        drag(f"{own}/slow/slow.txt")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        shell("input", "keycombination", "113", "59", "48")  # Ctrl+Shift+T
        time.sleep(8)
        still().save(work / "dragged-left.png")
        shell("input", "keyevent", "111")
        time.sleep(1)
        shell("input", "keyevent", "66")
        held("its tab left meanwhile, it is not sent", arrived(4) == {})

        for what, uris in ("one not to be read", [f"{own}/plain/one.txt", f"{own}/none/none.txt"]), ("one that breaks off", [f"{own}/broken/broken.txt"]), ("puritty's own key", [f"file:///data/data/{APP}/files/.ssh/id_ed25519"]):
            drag(*uris)
            time.sleep(1)
            still().save(work / f"dragged-{what.split()[-1]}.png")
            front()
            shell("input", "keyevent", "66")
            got = arrived(4)
            held(f"{what} sends nothing", got == {}, said(got))

        held("what was copied is in puritty's own cache", len(copies()) >= 4, copies())
        before = copies()
        files(True)
        shell("mkdir", "-p", "/sdcard/Download/puritty-drag/in")
        for name in "puritty-drag/one.txt", "puritty-drag/in/two.txt":
            shell(f"echo {name} > /sdcard/Download/{name}")
        drag("content://com.android.externalstorage.documents/document/primary%3ADownload%2Fpuritty-drag")
        front()
        shell("input", "keyevent", "66")
        time.sleep(4)
        it = sent_to / "puritty-drag"
        held("a folder of the device's is sent whole, and not copied first", it.is_dir() and {str(p.relative_to(it)): p.read_text() for p in it.rglob("*.txt")} == {"one.txt": "puritty-drag/one.txt\n", "in/two.txt": "puritty-drag/in/two.txt\n"} and copies() == before, [str(p) for p in sent_to.rglob("*")])
        shell("rm", "-r", "/sdcard/Download/puritty-drag")
        files(False)
        log = shell("logcat", "-d")
        held("nothing in the log fell over", "FATAL EXCEPTION" not in log)
        shell("am", "force-stop", DRAG)
        shell("pm", "clear", APP)

    def pastes():
        """What another app copied, pasted; and a window closed with a session open (docs/android.md AN23)."""
        words = "persimmonpie"

        def within(seconds, test):
            end = time.time() + seconds
            while time.time() < end:
                if test():
                    return True
                time.sleep(0.3)
            return bool(test())

        def copied():
            dragging("copy", words)
            shell("am", "force-stop", DRAG)
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(1)

        def clicked(button, times=1):
            return [("move", -3000, -3000), ("move", 90, 90)] + [("button", button, 1), ("button", button, 0)] * times

        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        shell("input", "tap", "2100", "241")
        connect("pastes")
        for how, events in [("the middle button", clicked(274)), ("Ctrl+Shift+V", [("k", 29, 42, 47)]), ("Shift+Insert", [("k", 42, 110)])]:
            copied()
            it = sent("paste-" + how.replace(" ", "-"), "", events)
            held(f"another app's text is pasted by {how}", it == words.encode(), it)
        it = sent("paste-right", "", clicked(273))
        held("and not by the right one", it == b"", it)
        # what the mouse selects here is the clipboard too; what a finger does is not, or it could paste nothing else
        (work / "quinces").write_text("quince " * 1500 + "\n")  # wherever the pointer comes to
        command("clear")
        command(f"cat {work}/quinces")
        time.sleep(1)
        devices(clicked(272, 2))
        still().save(work / "paste-mouse.png")
        it = sent("paste-selected", "", clicked(274))
        held("a word the mouse selected is pasted", it == b"quince", it)
        copied()
        command("clear")
        command(f"cat {work}/quinces")
        time.sleep(1)
        shell("input", "swipe", "300", "300", "300", "300", "900")
        time.sleep(1)
        still().save(work / "paste-held.png")
        shell("input", "tap", "1500", "150")
        time.sleep(1)
        it = sent("paste-after-finger", "", [("k", 29, 42, 47)])
        held("one a finger selected takes nothing's place", it == words.encode(), it)

        def closed():
            shell("am", "stack", "remove", re.search(r"taskId=(\d+): \S*" + re.escape(".Puritty"), shell("am", "stack", "list"))[1])

        def asking():
            return "End the session?" in shell("dumpsys", "notification", "--noredact").split("Notification List:", 1)[-1].split("mArchive", 1)[0]

        def pid():
            return subprocess.run([*adb, "shell", "pidof", APP], capture_output=True, text=True).stdout.strip()
        shell("appops", "set", APP, "SYSTEM_ALERT_WINDOW", "default")  # which clearing an app does not
        shell("settings", "put", "global", "background_activity_starts_enabled", "0")
        session = pid()

        def there():
            return ".Puritty" in re.search(r"ResumedActivity:? ?=?.*", shell("dumpsys", "activity", "activities"))[0]

        def holders():
            return ".Again" in shell("am", "stack", "list")
        # The close button, twice: each time long after puritty last opened a window, when Android no longer lets it for that.
        for n in "once", "again":
            time.sleep(11)
            closed()
            held(f"closed {n}, the window comes back to ask", within(4, there) and pid() == session, pid())
            time.sleep(2)
            shot().save(work / f"paste-back-{n}.png")
            held("with no notification, and nothing left over it", not asking() and not holders(), shell("am", "stack", "list"))
            devices([("k", 1)])
        # Out of sight, as from the list of recent apps, Android refuses it.
        shell("input", "keyevent", "3")
        time.sleep(11)
        closed()
        held("the window not let back, a notification asks", within(6, asking) and pid() == session, pid())
        time.sleep(1)
        shot().save(work / "paste-asked.png")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(1.5)
        held("which goes as the window comes", not asking() and pid() == session)
        devices([("k", 1)])
        shell("input", "keyevent", "3")
        time.sleep(11)  # for ten seconds after a window of its own Android may let an app open another
        closed()
        held("asked again", within(6, asking), "the window came back" if ".Puritty" in shell("dumpsys", "activity", "activities").split("ResumedActivity", 1)[-1][:200] else "")
        shell("cmd", "statusbar", "expand-notifications")
        time.sleep(1.5)
        shot().save(work / "paste-shade.png")
        # The leave by which it comes back from anywhere, and the page for it (AN27).
        tap("Ask in the window.")
        held("it opens Android's page for its leave", within(6, lambda: "com.android.settings" in re.search(r"ResumedActivity:? ?=?.*", shell("dumpsys", "activity", "activities"))[0]))
        shot().save(work / "paste-leave.png")
        shell("appops", "set", APP, "SYSTEM_ALERT_WINDOW", "allow")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(1)
        devices([("k", 1)])
        shell("input", "keyevent", "3")
        time.sleep(11)
        closed()
        held("with it, the window comes back though it was out of sight", within(5, there) and pid() == session and not asking(), pid())
        time.sleep(1.5)
        devices([("k", 1)])
        shell("appops", "set", APP, "SYSTEM_ALERT_WINDOW", "default")
        shell("input", "keyevent", "3")
        time.sleep(11)
        closed()
        held("and without it, not", within(6, asking))
        shell("cmd", "statusbar", "expand-notifications")
        time.sleep(1.5)
        tap("End")
        held("and its End ends the session", within(8, lambda: not pid()) and not asking(), pid())
        held("with nothing left in Android's list", serviced() == (False, None), serviced())
        shell("cmd", "statusbar", "collapse")

        # A floating window comes back where it was, and as large (AN28).
        def place():
            return (re.search(r"taskId=\d+: \S*\.Puritty bounds=(\S+)", shell("am", "stack", "list")) or [0, None])[1]
        shell("am", "start", "-W", "--windowingMode", "5", "-n", f"{APP}/.Puritty")
        time.sleep(4)
        connect("floating")
        shell("am", "task", "resize", re.search(r"taskId=(\d+): \S*\.Puritty ", shell("am", "stack", "list"))[1], "40", "100", "1700", "1200")
        time.sleep(11)
        was = place()
        closed()
        time.sleep(3)
        held("a floating window comes back to its place", was == "[40,100][1700,1200]" == place(), f"{was}, then {place()}")
        shell("settings", "delete", "global", "background_activity_starts_enabled")
        shell("pm", "clear", APP)

    def fonts():
        """Fonts brought in by Android's own page, listed, chosen and drawn (docs/android.md AN22)."""
        mine = f"puritty-test-{os.getpid()}"
        have = ROOT / "vendor/wezterm/assets/fonts"
        with zipfile.ZipFile(work / "zipped.zip", "w") as z:
            z.write(have / "FiraCode-Regular.ttf", "FiraCode-Regular.ttf")
        (work / "words.ttf").write_text("not a font, whatever its name says\n")
        files = {"zipped.zip": work / "zipped.zip", "words.ttf": work / "words.ttf", **{n: have / n for n in ("Roboto-Medium.ttf", "FiraCode-Regular.ttf", "JetBrainsMono-Regular.ttf", "JetBrainsMono-Bold.ttf")}}
        shell("mkdir", "-p", "/sdcard/Download")
        for name, file in files.items():
            subprocess.run([*adb, "push", file, f"/sdcard/Download/{mine}-{name}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def own(*words):
            return subprocess.run([*adb, "exec-out", "run-as", APP, *words], capture_output=True).stdout

        def family():
            return re.findall(rb'family = "(.*)"', own("cat", "files/.config/puritty/config.toml"))

        def page():
            """The last row of the font's list: Android's page for files."""
            shell("input", "tap", "2100", "241")
            time.sleep(1)
            shell("input", "keyevent", *["20"] * 12)
            time.sleep(0.5)
            still().save(work / "fonts-list.png")
            shell("input", "keyevent", "66")
            time.sleep(1.5)

        def bring(name):
            page()
            if not tap(f"{mine}-{name}"):
                raise SystemExit(f"{name} is not on the page that opened")
            time.sleep(2)
            still().save(work / f"font-{name}.png")

        def kept():
            return own("ls", "files/.local/share/fonts").decode().split()

        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        shell("input", "keycombination", "113", "55")
        time.sleep(2)
        shell("input", "tap", "123", "203")
        time.sleep(1)
        for name, why in [("zipped.zip", "a .zip"), ("words.ttf", "a file that is no font"), ("Roboto-Medium.ttf", "a font of uneven widths")]:
            bring(name)
            held(f"{why} is not kept", not kept() and not family(), (kept(), family()))
        bring("FiraCode-Regular.ttf")
        held("a font is kept as it is", own("cat", f"files/.local/share/fonts/{mine}-FiraCode-Regular.ttf") == files["FiraCode-Regular.ttf"].read_bytes())
        held("and is the font", family() == [b"Fira Code"], family())
        page()
        # several at once: one held, the next tapped, and the page's own button
        tap(f"{mine}-JetBrainsMono-Regular.ttf", hold=True)
        time.sleep(1)
        tap(f"{mine}-JetBrainsMono-Bold.ttf")
        time.sleep(1)
        still().save(work / "fonts-chosen.png")
        tap("Select") or tap("Open")
        time.sleep(2)
        still().save(work / "fonts-two.png")
        held("two at once are both kept", len(kept()) == 3, kept())
        held("and their family is the font", family() == [b"JetBrains Mono"], family())
        # drawn: each font's letters are its own, and its own bold is not the regular made bolder
        shell("input", "keyevent", "111")
        time.sleep(1)

        def drawn(name, *without):
            shell("am", "force-stop", APP)
            for it in without:
                own("mv", f"files/.local/share/fonts/{mine}-{it}", f"files/.local/share/fonts/.{it}")
            own("sed", "-i", f's/^family = .*/family = "{name}"/', "files/.config/puritty/config.toml")
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(3)
            shell("input", "tap", "2100", "241")
            connect(f"font-{len(seen)}")
            command(f"cat {work}/letters -")
            time.sleep(1.5)
            picture = still()
            picture.save(work / f"drawn-{len(seen)}.png")
            return picture.crop((0, 60, 1200, 110))
        (work / "letters").write_text("\x1b[2J\x1b[H\x1b[1mBold agR 0123\x1b[0m plain agR 0123\n")
        seen = []
        for it in (("JetBrains Mono",), ("JetBrains Mono", "JetBrainsMono-Bold.ttf"), ("Fira Code",), ("monospace",)):
            seen.append(drawn(*it))
        held("each is drawn in its own letters, and its own bold", len({p.tobytes() for p in seen}) == 4)
        said = [l for l in shell("logcat", "-d").splitlines() if "W puritty" in l or "FATAL" in l]
        held("nothing in the log of fonts", not said, "\n".join(said[:8]))
        shell(f"rm /sdcard/Download/{mine}-*")
        shell("pm", "clear", APP)

    def drops():
        """A session the network ends connected again by itself (docs/ssh-client.md SC55)."""
        way = Between(port)

        def every():
            return (work / "log").read_text().count("Accepted publickey")

        before = every()

        def logins():
            return every() - before

        def again(name, since, seconds):
            """One more login within the time, and its shell answers."""
            began = time.time()
            while logins() <= since and time.time() - began < seconds:
                time.sleep(0.2)
            took = time.time() - began
            time.sleep(1.5)
            mark = work / f"again{since}"
            command(f"touch {mark}")
            end = time.time() + 10
            while not mark.exists() and time.time() < end:
                time.sleep(0.2)
            held(f"{name}, after {took:.0f} s", logins() == since + 1 and mark.exists(), f"{logins() - since} logins, shell {mark.exists()}")

        def network(on):
            for kind in "wifi", "data":
                shell("svc", kind, "enable" if on else "disable")

        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        command(f"{getpass.getuser()}@10.0.2.2:{way.port}")
        time.sleep(3)
        shell("input", "text", "a")  # the host's key, remembered: a later connection asks nothing
        time.sleep(2)
        command(f"touch {work}/drops")
        until(work / "drops")

        # the device's sleep (docs/android.md AN29): an emulator's screen off is none, and a clock set forward is what one leaves
        shell("input", "keyevent", "223")
        time.sleep(7)
        shell("input", "keyevent", "224")
        shell("wm", "dismiss-keyguard")
        time.sleep(12)
        held("a session that answers is left after the screen was off", logins() == 1, logins())
        way.silent = list(way.pairs)  # and a new one goes through
        shell("input", "keyevent", "223")
        time.sleep(7)
        shell("input", "keyevent", "224")
        shell("wm", "dismiss-keyguard")
        again("gone silent while the screen was off, and noticed", 1, 14)
        way.silent = list(way.pairs)
        shell("su", "0", "date", "@" + str(int(shell("date", "+%s")) + 300))
        again("gone silent while the device slept, and noticed", 2, 20)
        shell("su", "0", "date", "@" + str(int(shell("date", "+%s")) - 300))

        way.cut(refuse=False)
        again("reset, it connects again", 3, 20)

        way.cut(refuse=True)
        time.sleep(5)
        shot().save(work / "waiting.png")
        held("kept by Android while it waits", serviced()[0], serviced())
        way.up()
        again("refused for a while, and connects again", 4, 25)

        way.cut(refuse=True)
        time.sleep(6)
        way.up()
        shell("input", "keyevent", "66")  # what was meant for the shell
        again("Enter connects now, and closes nothing", 5, 6)

        shell("input", "keyevent", "3")  # Home: puritty behind
        time.sleep(2)
        way.cut(refuse=True)
        time.sleep(8)
        way.up()
        began = time.time()
        while logins() < 7 and time.time() - began < 40:
            time.sleep(0.2)
        held(f"connected again behind other apps, after {time.time() - began:.0f} s", logins() == 7 and serviced()[0], (logins(), serviced()))
        way.cut(refuse=True)
        time.sleep(12)
        way.up()
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        again("brought to the front, it connects at once", 7, 4)

        network(False)
        time.sleep(8)
        shot().save(work / "network.png")
        network(True)
        again("Android's network turned off and on", 8, 25)

        way.silent = list(way.pairs)
        again("the connection gone silent, and noticed", 9, 170)

        way.cut(refuse=True)
        time.sleep(4)
        shell("input", "keyevent", "111")  # Escape
        time.sleep(1)
        shot().save(work / "stopped.png")
        way.up()
        time.sleep(18)
        held("Escape stops it", logins() == 10 and not serviced()[0], (logins(), serviced()))
        shell("input", "text", "r")
        again("and R connects", 10, 5)

        network(False)
        shell("am", "force-stop", APP)
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(6)
        command(f"{getpass.getuser()}@10.0.2.2:{way.port}")
        time.sleep(4)
        shot().save(work / "unconnected.png")
        network(True)
        again("a first connection with no network is made once there is one", 11, 25)
        fatal = [l for l in shell("logcat", "-d").splitlines() if re.search(r"FATAL|E puritty", l)]
        held("nothing in the log of drops", not fatal, fatal[:3])
        way.cut(refuse=True)
        shell("am", "force-stop", APP)
        shell("pm", "clear", APP)

    def korean():
        """Korean composed by an input method, and every key still a key through it (docs/android.md AN19)."""
        made = ROOT / ".harness-work/android/puritty-ime.apk"
        if not made.exists() or made.stat().st_mtime < max(f.stat().st_mtime for f in (ROOT / "harness/android/ime").rglob("*")):
            raise SystemExit("run harness/android/ime/build.sh first")
        subprocess.run([*adb, "install", "-r", made], check=True, stdout=subprocess.DEVNULL)
        was = shell("settings", "get", "secure", "default_input_method").strip()
        shell("ime", "enable", "org.puritty.ime/.Korean")
        shell("ime", "set", "org.puritty.ime/.Korean")
        try:
            shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
            shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(3)
            connect("korean")
            held("the test's input method is the one in use", shell("settings", "get", "secure", "default_input_method").strip() == "org.puritty.ime/.Korean")
            table = [k for k in KEYS if k[0] != "29+57"]
            for name, modes, table in ("keys", "", table), ("kitty", "\x1b[>31u", KITTY):
                got, want = sent(f"ime-{name}", modes, [("k", *map(int, k.split("+"))) for k, _ in table]), b"".join(b for _, b in table)
                held(f"{name} through it, in English", got == want, f"\n  got  {got}\n  want {want}")
            at = dict(zip("qwertyuiopasdfghjklzxcvbnm ", [*range(16, 26), *range(30, 39), *range(44, 51), 57])) | {"\n": 28, "\b": 14, "<": 105}

            def typed(text):
                return [("k", 42, at[c.lower()]) if c.isupper() else ("k", at[c]) for c in text]

            for name, keys, want in [("a correction is made as it was asked for", [*typed("a teh"), ("k", 57), *typed("teh"), ("k", 39)], b"a teh\x7f\x7f\x7fthe teh\x7f\x7f\x7fthe;"),
                                     ("one that comes late, releases between, is too", [*typed("hte"), ("k", 57), *[("k", 29)] * 5, *typed("hte"), ("k", 57, 29, 42), *[("k", 29)] * 5, ("k", 39)], b"hte\x7f\x7f\x7fthe hte\x7f\x7f\x7fthe ;"),
                                     ("a Thai letter is as typed, and replaced with a key", [("k", 66), ("k", 65), ("k", 57)], "ก\x7fข ".encode()),
                                     ("what a method replaces with no key is replaced in its order", [*typed("ab"), ("k", 67), ("k", 29), ("k", 29)], b"ab\x7f\x7fxyz")]:
                got = sent("ime-" + name.split()[1], "", keys)
                held(name, got == want, f"got {got!r}, want {want!r}")
            turn = [("k", 42, 57)]
            for name, text, want in [("a word, and Enter", "dkssudgktpdy\n", "안녕하세요\r"), ("spaces and double letters", "dlTek Rhc ", "있다 꽃 "),
                                     ("a letter taken back while composed", "gks\br", "학"), ("one taken back once composed", "gks \b\b", "한 \x7f\x7f"),
                                     ("an arrow finishes a syllable", "rkqt<", "값\x1b[D"), ("a last consonant goes on", "ekfrdl", "닭이"), ("two joined, then a vowel", "ekfrk", "달가")]:
                got = sent("ime-" + name.split()[0] + str(len(text)), "", [*turn, *typed(text), *turn]).decode(errors="replace")
                held(f"Korean: {name}", got == want, f"got {got!r}, want {want!r}")
            # a method that leaves Backspace to the app, as ChromeOS's does (AN30): the syllable goes, and is not gone on with
            got = sent("ime-left", "", [("k", 64), *turn, *typed("dkssyg\b\bk\n"), *turn]).decode(errors="replace")
            held("Korean: a syllable taken back stays so", got == "안눃\x7f\x7fㅏ\r", f"got {got!r}")
            # one that leaves it only while nothing is before the cursor (AN31): the last letter goes, and the rest is gone on with
            got = sent("ime-asks", "", [("k", 62), *turn, *typed("sk\bsk\n"), *typed("dkssyg\b\b\b\bk\n"), *turn]).decode(errors="replace")
            held("Korean: a letter taken back by a method that asks what is there", got == "ㄴ나\r안\x7fㅏ\r", f"got {got!r}")
            # the same once a syllable before it is done with (AN32)
            got = sent("ime-after", "", [*turn, *typed("dkssy\bu\n"), *typed("sodkss\b\bsud\n"), *turn]).decode(errors="replace")
            held("Korean: a letter taken back after another syllable", got == "안녀\r내안\x7f녕\r", f"got {got!r}")
            command("clear")
            devices([*turn, *typed("gksrmf")])
            still().save(work / "composing.png")
            devices([*turn, ("k", 29, 46)])
            shell("input", "keyevent", "66")
            devices([("k", 29, 42, 33)])
            time.sleep(1)
            devices([*turn, *typed("cktrl"), *turn])
            still().save(work / "find.png")
            fatal = [l for l in shell("logcat", "-d").splitlines() if re.search(r"FATAL|E puritty", l)]
            held("nothing in the log of Korean", not fatal, fatal[:3])
        finally:
            shell("ime", "set", was)
            shell("pm", "uninstall", "org.puritty.ime")
            shell("am", "force-stop", APP)
            shell("pm", "clear", APP)

    def touch():
        """A phone's screen, fingers and the screen's keyboard, with the row of keys above it (docs/android.md AN20)."""
        def described(what):
            """A button's middle, by what it is said to be."""
            for _ in range(5):
                shell("uiautomator", "dump", "/data/local/tmp/ui.xml")
                at = re.search(rf'content-desc="{re.escape(what)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', shell("cat", "/data/local/tmp/ui.xml"))
                if at:
                    a, b, c, d = map(int, at.groups())
                    return (a + c) // 2, (b + d) // 2
            raise SystemExit(f"no {what} on the screen")

        def fingers(*paths, times=1, held=0):
            """Fingers down together, each along its own line, on a touchscreen of uinput's: as quick taps when `times` is more, and still for `held` ms first."""
            # A touchscreen is the real screen's size, and the phone's is drawn in the middle of that, as large as fits.
            size = [int(n) for n in re.search(r"Physical size: (\d+)x(\d+)", subprocess.run([*adb, "shell", "wm", "size"], capture_output=True, text=True).stdout).groups()]
            fit = min(size[0] / 1080, size[1] / 2400)
            paths = [[round((size[n % 2] - (1080, 2400)[n % 2] * fit) / 2 + v * fit) for n, v in enumerate(path)] for path in paths]
            screen = dict(id=3, command="register", name="puritty touch", vid=0x18D1, pid=0x103, bus="usb",
                        configuration=[dict(type=t, data=d) for t, d in [(100, [1, 3]), (101, [330]), (103, [47, 53, 54, 57]), (110, [1])]],
                        abs_info=[dict(code=c, info=dict(value=0, minimum=0, maximum=m, fuzz=0, flat=0, resolution=0)) for c, m in [(47, 9), (53, size[0] - 1), (54, size[1] - 1), (57, 65535)]])
            out = []
            for step in (0, 20) * times if times > 1 else range(21):
                ev = []
                for n, (x, y, u, v) in enumerate(paths):
                    ev += [3, 47, n] + ([3, 57, n + 1] if step == 0 else []) + [3, 53, x + (u - x) * step // 20, 3, 54, y + (v - y) * step // 20]
                out += [dict(id=3, command="inject", events=ev + ([1, 330, 1] if step == 0 else []) + [0, 0, 0]), dict(id=3, command="delay", duration=held if step == 0 and held else 20)]
                if times > 1 and step:
                    out += [dict(id=3, command="inject", events=[v for n in range(len(paths)) for v in (3, 47, n, 3, 57, -1)] + [1, 330, 0, 0, 0, 0]), dict(id=3, command="delay", duration=80)]
            out += [dict(id=3, command="inject", events=[v for n in range(len(paths)) for v in (3, 47, n, 3, 57, -1)] + [1, 330, 0, 0, 0, 0]), dict(id=3, command="delay", duration=500)]
            p = subprocess.Popen([*adb, "shell", "uinput", "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
            # The touches only once Android has the touchscreen, and each at its time from here: uinput's own delays are
            # counted from the touchscreen's making on 16, and closing the pipe loses what a slow start has not sent.
            print(json.dumps(screen), file=p.stdin, flush=True)
            end = time.time() + 15
            while "puritty touch" not in subprocess.run([*adb, "shell", "dumpsys", "input"], capture_output=True, text=True).stdout:
                if time.time() > end:
                    raise SystemExit("Android has not taken the test's touchscreen")
                time.sleep(0.2)
            time.sleep(0.7)
            for e in out:
                if e["command"] == "delay":
                    time.sleep(e["duration"] / 1000)
                else:
                    print(json.dumps(e), file=p.stdin, flush=True)
            p.stdin.close()
            p.wait()

        # The emulator's own keyboard at this size: ten keys a row, the second row half a key in, the third after Shift.
        board = {c: (54 + 108 * n, 1694) for n, c in enumerate("qwertyuiop")} | {c: (108 + 108 * n, 1857) for n, c in enumerate("asdfghjkl")} | {c: (216 + 108 * n, 2022) for n, c in enumerate("zxcvbnm")} | {"\b": (1010, 2022), " ": (540, 2187), "\n": (1000, 2187)}

        def tapped(*all):
            """In one shell, so that they come as fast as fingers."""
            shell("; ".join(f"input tap {x} {y}" for x, y in all))

        def got(name, modes, *all, then=lambda: None):
            path = work / f"touch-{name}"
            command(f"python3 {work}/read.py {path} {modes.encode().hex() or '00'}")
            until(path)
            if all:
                tapped(*all)
            then()
            until(f"{path}.over")
            time.sleep(0.5)
            return path.read_bytes()

        def run(name, script):
            """A script by its name: `input text` is Android's shell's to read first, which would take its marks as its own."""
            (work / name).write_text(script)
            command(f"sh {work}/{name}")

        def cells():
            run("size.sh", f"stty size > {work}/cells.new; mv {work}/cells.new {work}/cells")
            until(work / "cells")
            rows, cols = map(int, (work / "cells").read_text().split())
            (work / "cells").unlink()
            return rows, cols

        def within(seconds, true):
            end = time.time() + seconds
            while not (it := true()) and time.time() < end:
                time.sleep(0.2)
            return it

        def shown():
            """By its own white: Android says so some seconds before a first one is drawn."""
            it = shot()
            return min(it.getpixel((540, 1950) if it.height > it.width else (540, 900))) > 200

        def bar(part):
            """A tap on the little bar over a selection, a window of its own that uiautomator does not see: found by its white."""
            at = shot().crop((0, 60, 1080, 1300)).point(lambda v: 255 if v > 222 else 0).convert("L").point(lambda v: 255 if v == 255 else 0).getbbox()
            if not at or at[2] - at[0] < 300:
                return False
            tapped((at[0] + int((at[2] - at[0]) * part), 60 + (at[1] + at[3]) // 2))
            time.sleep(0.5)
            return True

        turning = shell("settings", "get", "system", "accelerometer_rotation").strip()
        shell("settings", "put", "system", "accelerometer_rotation", "0")
        shell("settings", "put", "system", "user_rotation", "0")
        shell("wm", "size", "1080x2400")
        shell("wm", "density", "420")
        shell("settings", "put", "secure", "show_ime_with_hard_keyboard", "1")
        try:
            time.sleep(2)
            shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
            shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(3)
            tapped((800, 1200))
            held("a tap brings the screen's keyboard", within(15, shown))
            hosts = still()

            def same(one, other):
                """The same list, a few pixels higher or lower: what is left of the last row is shared above and below, and the keyboard comes and goes."""
                return any(alike(one.crop((0, 450, 1080, 1000)), other.crop((0, 450 + d, 1080, 1000 + d))) for d in range(-50, 51))

            hosts.save(work / "phone-hosts.png")
            top = (0, 70, 1080, 1200)
            tapped((143, 148))
            pages = still()
            pages.save(work / "phone-pages.png")
            shell("input", "keyevent", "111")
            held("the pages' list opens, and Esc closes it alone", not alike(hosts.crop(top), pages.crop(top)) and same(hosts, still()))
            tapped((143, 148), (540, 345))
            time.sleep(1)
            window = still()
            window.save(work / "phone-window.png")
            tapped((143, 148), (540, 957))
            held("a page is chosen by a tap, and the hosts again", not alike(window.crop(top), pages.crop(top)) and not alike(window.crop(top), hosts.crop(top)) and same(hosts, still()))
            shell("input", "keyevent", "19")
            tapped((730, 305))
            # the words "O: trust once" tapped, and no key
            connect("touch", trust=lambda: (still().save(work / "phone-trust.png"), tapped((560, 1304))))
            held("a question is answered by a tap on its words", True)
            still().save(work / "phone-shell.png")
            row = {k: described(k) for k in ("Escape", "Tab", "Ctrl", "Alt", "Left", "Down", "Up", "Right")}
            b, ctrl, alt = board, row["Ctrl"], row["Alt"]
            for name, taps, want in [("letters", [b["l"], b["s"], b[" "], b["a"], b["\n"]], b"ls a\r"), ("one taken back", [b["a"], b["b"], b["\b"], b["c"]], b"ab\x7fc"),
                                     ("the row", [row["Escape"], row["Tab"], row["Left"], row["Down"], row["Up"], row["Right"]], b"\x1b\t\x1b[D\x1b[B\x1b[A\x1b[C"),
                                     ("Ctrl for one key", [ctrl, b["c"], b["c"]], b"\x03c"), ("Ctrl held", [ctrl, ctrl, b["a"], b["b"], ctrl, b["b"]], b"\x01\x02b"),
                                     ("taken back after Ctrl", [b["a"], ctrl, b["e"], b["\b"]], b"a\x05\x7f"), ("Alt", [alt, b["x"], b["x"]], b"\x1bxx"),
                                     ("Ctrl and an arrow", [ctrl, row["Right"], row["Right"]], b"\x1b[1;5C\x1b[C"), ("a word, then the row", [b["a"], b["b"], row["Left"], b["c"]], b"ab\x1b[Dc")]:
                it = got(name.replace(" ", "-").replace(",", ""), "", *taps)
                held(f"touch: {name}", it == want, f"got {it}, want {want}")
            it = got("tap", "\x1b[?1000h\x1b[?1006h", (540, 700))
            held("a tap is a click to a program that asked", re.fullmatch(rb"\x1b\[<0;(\d+;\d+)M\x1b\[<0;\1m", it), it)
            it = got("two-taps", "\x1b[?1000h\x1b[?1006h", then=lambda: fingers((540, 700, 540, 700), times=2))
            held("two quick taps are two clicks", it.count(b"M") == 2 and it.count(b"m") == 2, it)
            it = got("drag", "\x1b[?1000h\x1b[?1006h", then=lambda: shell("input", "swipe", "540", "500", "540", "1100", "1000"))
            held("a drag down is its wheel, up", re.fullmatch(rb"(\x1b\[<64;\d+;\d+M){6,}", it), it)
            run("seq.sh", "clear; seq 300")
            was = still()
            shell("input", "swipe", "540", "500", "540", "1100", "300")
            back = still()
            held("a drag scrolls back", not alike(*(i.crop((0, 70, 1080, 1370)) for i in (was, back))))
            shell("input", "swipe", "540", "1100", "540", "400", "80")
            end = still()
            for n, i in enumerate((was, back, end)):
                i.save(work / f"phone-scroll-{n}.png")
            # the terminal alone: the keyboard has a strip of its own that changes
            held("and a flick to the end again", alike(*(i.crop((0, 70, 1080, 1370)) for i in (was, end))))
            size = cells()
            fingers((440, 800, 140, 800), (640, 800, 940, 800))
            large = cells()
            held("fingers apart: larger", large[1] < size[1], f"{size} to {large}")
            fingers((140, 800, 440, 800), (940, 800, 640, 800))
            held("together: smaller", cells()[1] > large[1], f"{large} to {cells()}")
            run("words.sh", "clear; for i in $(seq 12); do echo persimmon persimmon persimmon; done")
            still()
            shell("input", "swipe", "150", "420", "150", "420", "900")
            time.sleep(1)
            still().save(work / "phone-selected.png")
            held("a finger held offers to copy", bar(0.17))
            path = work / "touch-paste"
            command(f"python3 {work}/read.py {path} 00 8")  # a hold and two pictures come first
            until(path)
            shell("input", "swipe", "250", "900", "250", "900", "900")
            time.sleep(1)
            found = bar(0.47)
            until(f"{path}.over")
            held("and to paste", found and path.read_bytes() == b"persimmon", path.read_bytes())
            tapped(described("Menu"))
            held("the keyboard makes room for the menu", within(5, lambda: not shown()))
            still().save(work / "phone-menu.png")
            shell("input", "keyevent", "111")
            held("and is back after it", within(15, shown))
            shell("input", "keycombination", "113", "7")  # the font's size as it was
            time.sleep(1)

            def grips(it):
                """The middles of a selection's two handles, by their blue, or None."""
                blue = it.crop((0, 70, 1080, 1370)).convert("RGB")
                px, seen = blue.load(), []
                for y in range(0, blue.height, 3):
                    for x in range(0, blue.width, 3):
                        if px[x, y] == (0, 0x78, 0xD4):
                            seen.append((x, y + 70))
                if not seen:
                    return None
                parts = []
                for at in seen:
                    near = next((c for c in parts if abs(c[-1][0] - at[0]) < 60 and abs(c[-1][1] - at[1]) < 60), None)
                    near.append(at) if near else parts.append([at])
                return [tuple((min(v) + max(v)) // 2 for v in zip(*c)) for c in sorted((c for c in parts if len(c) > 20), key=lambda c: c[0][0])]

            def pasted(name):
                path = work / f"touch-{name}"
                command(f"python3 {work}/read.py {path} 00 6")
                until(path)
                shell("input", "keycombination", "113", "59", "50")
                until(f"{path}.over")
                time.sleep(0.5)
                return path.read_bytes()

            def handles(where):
                """A word held, its last end drawn a word further and its first a word back, and copied."""
                cell = 1080 / cells()[1]
                run("words.sh", "clear; for i in $(seq 12); do echo persimmon persimmon persimmon; done")
                still()
                x = round(cell * 14)  # the second word of three
                shell("input", "swipe", str(x), "420", str(x), "420", "900")
                time.sleep(1)
                both = grips(still()) or []
                held(f"{where}: a handle at each end of a selection", len(both) == 2, both)
                if len(both) != 2:
                    return
                (ax, ay), (bx, by) = both
                fingers((bx, by, round(bx + 10 * cell), by))
                time.sleep(0.5)
                fingers((ax, ay, round(ax - 10 * cell), ay))
                time.sleep(0.5)
                after = still()
                after.save(work / f"phone-handles-{where.replace(' ', '-')}.png")
                held(f"{where}: each end is drawn, and its handle is whole at the edge", len(grips(after) or []) == 2 and grips(after)[0][0] >= 20 and bar(0.17), grips(after))
                it = pasted("handles-" + where.replace(" ", "-"))
                held(f"{where}: and what is between them copied", it == b"persimmon persimmon persimmon", it)

            handles("a terminal")
            run("words.sh", "clear; for i in $(seq 12); do echo persimmon persimmon persimmon; done")
            shell("input", "swipe", "250", "420", "250", "420", "900")
            time.sleep(1)
            tapped((800, 900))
            held("a tap lets go of it, and the handles go", not grips(still()))
            run("link.sh", "clear; for i in $(seq 12); do echo 'see https://example.com/some/page now'; done")
            still()
            shell("logcat", "-c")
            shell("input", "swipe", "300", "420", "300", "420", "900")
            time.sleep(1)
            still().save(work / "phone-link.png")
            held("a finger held on a link offers to open it", bar(0.15))
            held("and Android is asked for it", within(8, lambda: re.search(r"START u0.*VIEW.*example\.com", shell("logcat", "-d"))))
            time.sleep(2)
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
            time.sleep(2)
            if not shown():
                tapped((800, 1100))
                within(15, shown)
            shell("input", "keycombination", "113", "59", "33")
            time.sleep(2)
            shell("input", "keyevent", "111")  # Android's page for all files, not now
            time.sleep(2)
            side = still()
            side.save(work / "phone-files.png")
            tapped((250, 150))
            time.sleep(1)
            mine = still()
            mine.save(work / "phone-files-mine.png")
            tapped((700, 150))
            held("the file view's sides, by a tap on their heads", not alike(side.crop((0, 200, 1080, 1000)), mine.crop((0, 200, 1080, 1000))) and alike(side.crop((0, 200, 1080, 1000)), still().crop((0, 200, 1080, 1000))))
            held("which need no keyboard", not shown())
            tapped((1000, 150))  # its ×
            held("and it is back for the terminal", within(15, shown))

            def tty():
                run("tty.sh", f"tty > {work}/tty.new; mv {work}/tty.new {work}/tty")
                until(work / "tty")
                it = (work / "tty").read_text().strip()
                (work / "tty").unlink()
                return it

            def across(way, y=600):
                shell("input", "swipe", *map(str, ((800, y, 300, y) if way > 0 else (300, y, 800, y))), "150")
                time.sleep(1)

            it = got("across", "\x1b[?1000h\x1b[?1006h", then=lambda: across(1))
            held("a finger across is nothing to the program", it == b"", it)

            def tmux(*words):
                return subprocess.run(["tmux", "-L", work.name, "-f", "/dev/null", *words], env={k: v for k, v in os.environ.items() if not k.startswith("TMUX")}, capture_output=True, text=True).stdout.split()

            tmux("new", "-d", "-s", "work", "-n", "edit", "sh")
            for name in ("logs", "third"):
                tmux("new-window", "-d", "-t", "work:", "-n", name, "sh")
            try:
                # with no UTF-8 locale tmux makes "_" of the tabs in what it answers
                run("tmux.sh", f"LANG=C.UTF-8 exec tmux -L {work.name} -CC attach -t work")
                time.sleep(3)
                shell("input", "keyevent", "66")  # start it: yes
                time.sleep(3)
                handles("under tmux -CC")
                fingers((600, 600, 300, 600))
                held("under tmux -CC a finger across is its next window", tmux("display", "-p", "-t", "work", "#{window_index}") == ["1"])
                fingers((300, 600, 600, 600))
                held("and its window before", tmux("display", "-p", "-t", "work", "#{window_index}") == ["0"])
                tapped((886, 1344))  # the map's button, at the end of the windows' names
                held("the map is opened by a tap, with no keyboard", within(5, lambda: not shown()))
                time.sleep(1)
                still().save(work / "phone-map.png")
                fingers((786, 480, 786, 480), times=2)
                held("two taps on a window go to it", within(5, lambda: tmux("display", "-p", "-t", "work", "#{window_index}") == ["1"]))
                held("and the keyboard is back", within(15, shown))
                tapped((886, 1344))
                within(5, lambda: not shown())
                time.sleep(1)
                still()
                fingers((210, 670, 100, 480), held=800)
                held("a window held and dragged is put before the first", within(5, lambda: tmux("list-windows", "-t", "work", "-F", "#{window_name}") == ["third", "edit", "logs"]), tmux("list-windows", "-t", "work", "-F", "#{window_name}"))
                still().save(work / "phone-map-moved.png")
                shell("input", "keyevent", "111")
            finally:
                tmux("kill-server")
            within(15, shown)
            time.sleep(1)
            one = tty()
            shell("input", "keycombination", "113", "59", "48")
            time.sleep(3)
            shell("input", "text", "o")
            time.sleep(2)
            two = tty()
            at = []
            for way in (-1, 1, 1):
                across(way)
                at.append(tty())
            held("and goes to the tab before, the next, and round", one != two and at == [one, two, one], (one, two, at))
            still().save(work / "phone-tabs.png")
            amber = still().point(lambda v: v)
            amber = Image.composite(Image.new("L", amber.size, 255), Image.new("L", amber.size, 0), ImageChops.difference(amber, Image.new("RGB", amber.size, (255, 175, 0))).convert("L").point(lambda v: 255 if v < 4 else 0)).getbbox()
            held("the tab bar is made for a finger", amber and (amber[3] - amber[1]) / 2.625 > 30, amber)
            tapped((amber[2] + 60, amber[1] + 8))
            other = tty()
            tapped((amber[0] + 60, amber[3] - 8))
            held("and a tap at its top or its foot changes the tab", (other, tty()) == (two, one), (other, one, two))
            upright = cells()
            shell("settings", "put", "system", "user_rotation", "1")
            time.sleep(3)
            sideways = cells()
            still().save(work / "phone-sideways.png")
            # the bar of two tabs is a row more
            print(f"         rows and columns: {upright} upright, {sideways} sideways", flush=True)
            held("held sideways: wider, with seven rows over the keyboard", sideways[1] > 2 * upright[1] and sideways[0] >= 7, f"{upright} to {sideways}")
            shell("input", "keycombination", "113", "55")
            time.sleep(3)
            held("the settings opened send the keyboard away", within(5, lambda: not shown()))
            tapped((1200, 80))  # their search, beside the pages again
            held("and searching brings it", within(15, shown))
            still().save(work / "phone-sideways-settings.png")
            fatal = [l for l in shell("logcat", "-d").splitlines() if re.search(r"FATAL|E puritty", l)]
            held("nothing in the log of touch", not fatal, fatal[:3])
        finally:
            shell("settings", "put", "system", "user_rotation", "0")
            shell("settings", "put", "system", "accelerometer_rotation", turning)
            shell("settings", "delete", "secure", "show_ime_with_hard_keyboard")
            shell("wm", "density", "reset")
            shell("wm", "size", "reset")
            shell("am", "force-stop", APP)
            shell("pm", "clear", APP)

    def windows():
        """Windows of terminals, each a process and kept by itself, and its tabs opened again (docs/android.md AN18)."""
        def pid(n):
            return subprocess.run([*adb, "shell", "pidof", APP + (f":window{n}" if n > 1 else "")], capture_output=True, text=True).stdout.strip()

        def front(n):
            shell("am", "start", "-W", "-n", f"{APP}/.Puritty" + (str(n) if n > 1 else ""))

        def notices():
            return len(re.findall(r"android\.title=String \(An ssh session is open\)", shell("dumpsys", "notification", "--noredact")))

        def kept(n):
            return "isForeground=true" in shell("dumpsys", "activity", "services", f"{APP}/.Alive" + (str(n) if n > 1 else ""))

        def saved():
            return sorted(shell(f"run-as {APP} sh -c 'cd files; find . -name *.lock -path *puritty* -o -name *.held -o -path *puritty*windows*'").split())

        def close(of):
            task = re.search(r"taskId=(\d+): \S*" + re.escape(of) + r"[\s\]]", shell("am", "stack", "list"))
            if task:
                shell("am", "stack", "remove", task[1])
            return bool(task)

        def another():
            """From the settings' host list, with its quick connect."""
            devices([("k", 29, 51)])
            time.sleep(2)
            devices([("k", 105), *[("k", 108)] * 8, ("k", 28), ("k", 102)] if first[0] else [("k", 102)])
            first[0] = False
            still().save(work / f"list-{len(list(work.glob('list-*')))}.png")
            command(f"{getpass.getuser()}@10.0.2.2:{port}")
            time.sleep(4)

        first = [True]
        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh files/.config/puritty && cat > files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell(f"run-as {APP} sh -c 'cat > files/.config/puritty/config.toml'", input="[tabs]\nrestore = true\n")
        host = (work / "host.pub").read_text()
        shell(f"run-as {APP} sh -c 'cat > files/.ssh/known_hosts'", input=f"[10.0.2.2]:{port} {host}")
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        front(1)
        time.sleep(3)
        command(f"{getpass.getuser()}@10.0.2.2:{port}")
        time.sleep(3)
        command(f"touch {work}/w1")
        until(work / "w1")
        for n in 2, 3, 4:
            another()
            still().save(work / f"window{n}.png")
            command(f"touch {work}/w{n}")
            until(work / f"w{n}")
            held(f"window {n} is one of its own", bool(pid(n)) and kept(n) and notices() == n, f"pid {pid(n)!r} kept {kept(n)} notices {notices()}")
        four = [pid(n) for n in (1, 2, 3, 4)]
        another()
        still().save(work / "window5.png")
        held("no fifth", [pid(n) for n in (1, 2, 3, 4)] == four and len(set(four)) == 4, four)
        held("each has its own lock", len([f for f in saved() if "/windows/" in f and f.endswith(".lock.held")]) == 4, saved())
        close(".Settings")
        time.sleep(1)
        for _ in range(2):
            close(".Puritty2")
            time.sleep(1.5)
        time.sleep(3)
        held("one closed, the others kept", [bool(pid(n)) for n in (1, 2, 3, 4)] == [True, False, True, True] and notices() == 3 and kept(1) and kept(4), f"{[pid(n) for n in (1, 2, 3, 4)]} notices {notices()}")
        front(1)
        time.sleep(1)
        command(f"touch {work}/still")
        until(work / "still")
        front(1)
        another()
        still().save(work / "again2.png")
        held("its place is given again", bool(pid(2)) and notices() == 4, f"{pid(2)!r} {notices()}")
        # It is in front, and in a process of its own; long after puritty opened a window, when that alone lets it open no other.
        time.sleep(11)
        two = pid(2)
        close(".Puritty2")
        time.sleep(3)
        tasks = shell("am", "stack", "list")
        held("closed, it comes back to ask", pid(2) == two and "visible=true" in re.search(r"taskId=\d+: \S*\.Puritty2 .*", tasks + "taskId=0: .Puritty2 gone")[0] and ".Again" not in tasks, tasks)
        still().save(work / "asked2.png")
        devices([("k", 1)])
        for _ in range(12):  # the newest is written a moment after it opens
            before = [f for f in saved() if f.endswith(".toml")]
            if len(before) == 4:
                break
            time.sleep(1)
        held("the four are saved", len(before) == 4, saved())
        # Every process gone at once, as when the device is turned off: the four are opened again, each once.
        shell("am", "force-stop", APP)
        time.sleep(1)
        front(1)
        time.sleep(14)
        still().save(work / "restored.png")
        held("all four are opened again", all(pid(n) for n in (1, 2, 3, 4)) and notices() == 4, f"{[pid(n) for n in (1, 2, 3, 4)]} notices {notices()} {saved()}")
        said = [l for l in shell("logcat", "-d").splitlines() if "System.err" in l or "E puritty" in l or "FATAL" in l]
        held("nothing in the log of windows", not said, "\n".join(said[:8]))
        shell("pm", "clear", APP)

    server = None
    try:
        (work / "read.py").write_text(READ)
        (work / "scrolls.py").write_text(SCROLLS)
        for k in "host", "id":
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", work / k], check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        (work / "conf").write_text(f"Port {port}\nListenAddress 127.0.0.1\nHostKey {work}/host\nAuthorizedKeysFile {work}/id.pub\nStrictModes no\nUsePAM no\nPasswordAuthentication no\nPidFile none\nSubsystem sftp internal-sftp\n")
        server = subprocess.Popen([shutil.which("sshd") or "/usr/sbin/sshd", "-D", "-f", work / "conf", "-E", work / "log"],
                                  # a session of its outlives it, and would hold this test's output open
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run([*adb, "install", "-r", "-d", args.apk], check=True, stdout=subprocess.DEVNULL)
        if args.only in (None, "dragged", "pastes"):
            made = ROOT / ".harness-work/android/puritty-drag-test.apk"
            if not made.exists():
                raise SystemExit("harness/android/drag/build.sh makes the app this needs")
            subprocess.run([*adb, "install", "-r", made], check=True, stdout=subprocess.DEVNULL)
        shell("logcat", "-c")
        shell("pm", "clear", APP)
        if args.only in (None, "trace"):
            traces()
            shell("pm", "clear", APP)
        if args.only in (None, "menu"):
            menus()
            shell("pm", "clear", APP)
        if args.only in (None, "keys"):
            keys()
        if args.only in (None, "windows"):
            windows()
        if args.only in (None, "drops"):
            drops()
        if args.only in (None, "korean"):
            korean()
        if args.only in (None, "dragged"):
            dragged()
        if args.only in (None, "pastes"):
            pastes()
        if args.only in (None, "fonts"):
            fonts()
        if args.only in (None, "touch"):
            touch()
        if args.only in ("keys", "windows", "drops", "korean", "touch", "fonts", "pastes", "dragged", "menu", "trace"):
            sys.exit(1 if failures else 0)
        files(False)  # clear leaves what a run cut short had allowed
        shell(f"run-as {APP} sh -c 'mkdir -p files/.ssh && cat > files/.ssh/id_ed25519 && chmod 600 files/.ssh/id_ed25519'", input=(work / "id").read_text())
        shell("logcat", "-c")
        # Gilbert's Chromebook's scale, 1.375, at which a letter is no whole number of pixels wide.
        shell("wm", "density", "220")
        time.sleep(2)
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        shell("pm", "grant", APP, "android.permission.POST_NOTIFICATIONS")
        connect("in")
        held("connected", True)

        # Android 16 leaves an app no Ctrl+Space (docs/android.md AN16).
        table16 = [k for k in KEYS if k[0] != "29+57"] if int(shell("getprop", "ro.build.version.sdk")) >= 36 else KEYS
        for name, modes, table in ("keys", "", table16), ("kitty", "\x1b[>31u", KITTY):
            got, want = sent(name, modes, [("k", *map(int, k.split("+"))) for k, _ in (KEYS if table is table16 else table)]), b"".join(b for _, b in table)
            held(name, got == want, f"\n  got  {got}\n  want {want}")

        got = sent("mouse", "\x1b[?1003h\x1b[?1006h", [("move", -3000, -3000), ("move", 200, 200), ("button", 272, 1), ("move", 60, 0), ("button", 272, 0),
                   ("button", 273, 1), ("button", 273, 0), ("button", 274, 1), ("button", 274, 0), ("wheel", 1), ("wheel", -1)])
        # Where the pointer comes to is Android's to say; what was done there is not.
        said = [(r.split(b";")[0].decode(), r[-1:].decode()) for r in got.split(b"\x1b[<")[1:]]
        want = [("0", "M"), ("32", "M"), ("0", "m"), ("2", "M"), ("2", "m"), ("1", "M"), ("1", "m"), ("64", "M"), ("65", "M")]
        said = [s for s in said if s != ("35", "M")]
        while said[-2:] == [("65", "M")] * 2:  # a wheel turned fast is more steps, by Android's own rule
            said.pop()
        held("mouse", said == want, got)

        # A row drawn at once, and the same with each letter a style of its own, which is drawn at its own cell.
        words = "/usr/bin/pipewire MMMMiiii 0123456789 the quick brown fox jumps over it"
        apart = "".join(f"\x1b[38;2;{200 + n % 2};200;200m{c}" for n, c in enumerate(words))
        (work / "rows").write_text(f"\x1b[2J\x1b[H\x1b[38;2;200;200;200m{words}\r\n{apart}\x1b[0m\r\n")
        (work / "rows.sh").write_text(f"cat {work}/rows\nsleep 5\n")
        command(f"sh {work}/rows.sh")
        time.sleep(1.5)
        rows = still()
        text = [y for y in range(40, 400) if any(min(rows.getpixel((x, y))) > 120 for x in range(0, rows.width // 2, 1))]
        starts = [y for y in text if y - 1 not in text]
        ink = [[any(min(rows.getpixel((x, y))) > 120 for y in range(top, top + 14)) for x in range(rows.width)] for top in starts[:2]]
        # Where a letter's ink is in one row, the other has some within a pixel: a gap at one word's end is seen.
        apart = [x for a, b in (ink, ink[::-1]) for x, on in enumerate(a) if on and not any(b[max(0, x - 1):x + 2])] if len(ink) == 2 else None
        held("cells", apart == [] and sum(ink[0]) > 200, f"{len(ink)} rows, whose letters differ at {apart}")
        rows.save(work / "rows.png")
        time.sleep(4)

        for seed in 5, 6, 7:
            done = work / f"scrolls{seed}"
            command(f"python3 {work}/scrolls.py {seed} {done}")
            until(done)
            time.sleep(0.5)
            before = still()
            w, h = before.size
            shell("wm", "size", f"{w - 160}x{h}")
            time.sleep(1)
            shell("wm", "size", "reset")
            time.sleep(1)
            after = still()
            box = (0, 60, w, h - 130)
            # The emulator's screen itself differs by up to 3 in 255 at letters' edges, one time to another.
            bad = ImageChops.difference(before.crop(box), after.crop(box)).point(lambda v: 255 if v > 4 else 0).getbbox()
            colors = len(before.crop(box).getcolors(1 << 24))
            held(f"scrolls {seed}", bad is None and colors > 500, f"differ in {bad}, {colors} colors")
            if bad or args.keep:
                before.save(work / f"{seed}-before.png")
                after.save(work / f"{seed}-after.png")
            until(f"{done}.over")
        def pid(of):
            return subprocess.run([*adb, "shell", "pidof", of], capture_output=True, text=True).stdout.strip()

        def within(seconds, true):
            end = time.time() + seconds
            while not (it := true()) and time.time() < end:
                time.sleep(0.2)
            return it

        def front():
            return next((l for l in shell("dumpsys", "activity", "activities").splitlines() if "ResumedActivity" in l), "")

        # Kept running behind other apps while a session is open, and said so (docs/android.md AN16).
        session = pid(APP)
        held("the session is kept", serviced() == (True, "An ssh session is open"), serviced())
        shell("input", "keyevent", "3")  # home
        time.sleep(2)
        shell("am", "kill", APP)
        time.sleep(1)
        held("not ended behind", pid(APP) == session, f"session {session} now {pid(APP)!r}")
        command_file = work / "notice.sh"
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        command_file.write_text("printf '\\033]777;notify;puritty test;a <b> & c\\033\\\\'\n")
        command(f"sh {command_file}")
        held("a program's notification", within(5, lambda: "String (a <b> & c)" in shell("dumpsys", "notification", "--noredact")))
        plain = still()
        shell("cmd", "statusbar", "expand-notifications")
        time.sleep(1.5)
        still().save(work / "notice.png")
        # Unfolded by its arrow, the one nearest its title: where it is among the others is Android's to say.
        shell("uiautomator", "dump", "/data/local/tmp/ui.xml")
        seen = shell("cat", "/data/local/tmp/ui.xml")
        title = re.search(r'text="An ssh session is open"[^>]*bounds="\[\d+,(\d+)\]', seen)
        arrows = [list(map(int, m)) for m in re.findall(r'content-desc="Expand"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', seen)]
        if title and arrows:
            a, b, c, d = min(arrows, key=lambda m: abs((m[1] + m[3]) // 2 - int(title[1])))
            shell("input", "tap", str((a + c) // 2), str((b + d) // 2))
            time.sleep(1)
        still().save(work / "notice.png")
        held("its Close is there", tap("Close…"))
        time.sleep(1.5)
        shell("cmd", "statusbar", "collapse")
        still().save(work / "notice-close.png")
        held("Close asks first", ".Puritty" in front() and pid(APP) == session and not alike(plain, still()), front())
        devices([("k", 1)])
        held("and Esc keeps it", alike(plain, still()) and serviced()[0])

        # The file view, asked for the device's files first (docs/android.md AN15).
        name = f"puritty-test-{os.getpid()}"
        there, here = "/sdcard/Download", os.urandom(300000)
        (work / f"{name}-down").write_bytes(here)
        shell("mkdir", "-p", there)
        (work / "push").write_bytes(here[::-1])
        subprocess.run([*adb, "push", work / "push", f"{there}/{name}-up"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shell(f"echo climbed > {there}/{name}-climb")
        plain, session = still(), pid(APP)
        devices([("k", 29, 42, 18)])
        still().save(work / "files-asked.png")
        held("files asked for", not alike(plain, still()) and ".Puritty" in front(), front())
        devices([("k", 28)])
        held("Android's page opens", within(8, lambda: "ettings" in front() and APP not in front()), front())
        still().save(work / "files-page.png")
        files(True)
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        held("allowed, the session stays", pid(APP) == session, f"session {session} now {pid(APP)}")
        still().save(work / "files.png")

        def copied(path):
            devices([("k", 29, 38)])  # the path box, its path selected
            command(path)
            time.sleep(1.5)
            devices([("k", 63), ("k", 28)])  # F5, and yes to where
            time.sleep(2)

        copied(f"{work}/{name}-down")
        still().save(work / "files-down.png")
        got = subprocess.run([*adb, "exec-out", "cat", f"{there}/{name}-down"], capture_output=True).stdout
        held("copied to the device", got == here, f"{len(got)} bytes")
        devices([("k", 15)])
        copied(f"/storage/emulated/0/Download/{name}-up")
        still().save(work / "files-up.png")
        up = work / f"{name}-up"
        held("copied from the device", up.exists() and up.read_bytes() == here[::-1], "not there" if not up.exists() else "not the same")
        # puritty's own folder is the last of the places (docs/android.md AN33): chosen, and a file of it copied to the host
        shell(f"run-as {APP} sh -c 'cat > files/{name}-own'", input="of its own\n")
        devices([("k", 29, 25), *[("k", 108)] * 8])
        still().save(work / "files-places.png")
        devices([("k", 28)])
        time.sleep(1.5)
        shell("input", "text", f"{name}-own")
        devices([("k", 63), ("k", 28)])
        time.sleep(2)
        still().save(work / "files-own-folder.png")
        mine = work / f"{name}-own"
        held("copied from puritty's own folder", mine.exists() and mine.read_text() == "of its own\n", "not there" if not mine.exists() else "not the same")
        # No app may list what is above its folders: the way down is there all the same (docs/android.md AN34), from / to a file copied.
        devices([("k", 29, 38)])
        command("/")
        time.sleep(1)
        still().save(work / "files-top.png")
        for folder in "storage", "emulated", "0", "Download":
            command(folder)
            time.sleep(1)
        shell("input", "text", f"{name}-climb")
        devices([("k", 63), ("k", 28)])
        time.sleep(2)
        still().save(work / "files-climbed.png")
        climb = work / f"{name}-climb"
        held("from / down to a file, through folders Android lists for nobody", climb.exists() and climb.read_text() == "climbed\n", "not there" if not climb.exists() else "not the same")
        # A long list's scrollbar is dragged, not the file under it (docs/sftp.md FT70), its pointer let go of over the host's side.
        shell(f"mkdir {there}/{name}-many; cd {there}/{name}-many; for i in $(seq 1000 1999); do : > row$i; done")
        devices([("k", 29, 38)])
        command(f"/storage/emulated/0/Download/{name}-many")
        time.sleep(2)
        first = still()
        side = (0, 180, 1290, 1240)
        shell("input", "mouse", "swipe", "1256", "212", "1700", "1290", "600")
        time.sleep(1)
        down = still()
        down.save(work / "bar-down.png")
        devices([("k", 107)])  # End: the same rows, but for the last one's highlight
        rows = (60, 180, 1230, 1240)
        held("to its end", alike(down.crop(rows), still().crop(rows)), "not the last rows")
        held("the scrollbar drags", not alike(first.crop(side), down.crop(side)))
        shell("input", "mouse", "swipe", "1256", "1230", "1256", "150", "600")
        time.sleep(1)
        up = still()
        up.save(work / "bar-up.png")
        held("and back", alike(first.crop(rows), up.crop(rows)), "the list is not as it was")
        held("no file dragged with it", not list(work.glob("row*[0-9]")), "files were copied")
        devices([("k", 29, 42, 18)])

        # The settings: a window and a process of their own (docs/android.md AN14).
        session, small = pid(APP), still()
        devices([("k", 29, 51)])
        held("settings open", within(8, lambda: pid(f"{APP}:settings")) and within(5, lambda: ".Settings" in front()), front())
        settings = pid(f"{APP}:settings")
        time.sleep(2)
        still().save(work / "settings.png")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        devices([("k", 29, 51)])
        held("settings once", within(5, lambda: ".Settings" in front()) and pid(f"{APP}:settings") == settings, front())
        # A setting changed in the window is written under the lock, and is the terminal's at once: the file is watched.
        devices([("k", 108), ("k", 28), ("k", 29, 30), ("k", 3), ("k", 5), ("k", 28)])  # down to the font's size, its text replaced by 24
        time.sleep(1)
        still().save(work / "changed.png")
        wrote = shell(f"run-as {APP} sh -c 'cat files/.config/puritty/config.toml; ls -a files/.config/puritty'")
        held("settings written", "size = 24" in wrote and ".lock.held" in wrote, wrote)
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        held("settings read", ImageChops.difference(small, still()).getbbox() is not None, "the font is as it was")
        devices([("k", 29, 51)])
        within(5, lambda: ".Settings" in front())
        devices([("k", 1), ("k", 1), ("k", 1)])
        held("settings closed", within(6, lambda: not pid(f"{APP}:settings")) and pid(APP) == session, f"settings {pid(APP + ':settings')!r}, session {session} now {pid(APP)}")

        # A window's close button, as the system does it: the task removed, the program told once it is gone.
        def close(of):
            task = re.search(r"taskId=(\d+): \S*" + re.escape(of), shell("am", "stack", "list"))
            shell("am", "stack", "remove", task[1])

        devices([("k", 29, 51)])
        within(8, lambda: ".Settings" in front())
        close(".Settings")
        held("settings' close button", within(6, lambda: not pid(f"{APP}:settings")) and pid(APP) == session, f"settings {pid(APP + ':settings')!r}")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(1)
        kept = still()
        close(".Puritty")
        held("closed, it comes back", within(8, lambda: ".Puritty" in front()) and pid(APP) == session, f"{front()} session {session} now {pid(APP)}")
        time.sleep(1.5)
        asked = still()
        asked.save(work / "asked.png")
        held("the question is shown", not alike(kept, asked), "the window is as it was")
        devices([("k", 1)])
        held("kept", alike(kept, still()), "the window is not as it was")
        # And where the system lets an app open a window at any time.
        shell("settings", "put", "global", "background_activity_starts_enabled", "1")
        time.sleep(1)
        close(".Puritty")
        held("comes back", within(8, lambda: ".Puritty" in front()) and pid(APP) == session, front())
        time.sleep(1.5)
        held("and asks", alike(asked, still()), "not the same question")
        close(".Puritty")
        held("closed twice ends", within(8, lambda: not pid(APP)), f"still {pid(APP)}")
        time.sleep(2)
        held("for good", not pid(APP), f"again {pid(APP)}")  # Android starts a process again for an Activity it left
        held("and the notification goes", serviced() == (False, None), serviced())
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(4)
        shell("input", "keyevent", "3")
        time.sleep(2)
        shell("am", "kill", APP)
        held("with nothing open it is not kept", within(5, lambda: not pid(APP)), "Android left it running")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(4)
        close(".Puritty")
        held("nothing open ends at once", within(8, lambda: not pid(APP)), f"still {pid(APP)}")

        files(False)
        shell("pm", "revoke", APP, "android.permission.POST_NOTIFICATIONS")
        shell("am", "start", "-W", "-n", f"{APP}/.Puritty")
        time.sleep(3)
        connect("again", asked=True)
        plain = still()
        devices([("k", 29, 42, 18)])
        asked = still()
        devices([("k", 1)])
        time.sleep(1)
        own = still()
        own.save(work / "files-own.png")
        held("not now: the file view all the same", ".Puritty" in front() and not alike(asked, own) and not alike(plain, own), front())

        said = [l for l in shell("logcat", "-d").splitlines() if "System.err" in l or "E puritty" in l or "FATAL" in l]
        held("nothing in the log", not said, "\n".join(said[:8]))
    finally:
        shell("wm", "density", "reset")
        subprocess.run([*adb, "shell", f"rm -rf /sdcard/Download/puritty-test-{os.getpid()}-*"])
        shell("settings", "delete", "global", "background_activity_starts_enabled")
        subprocess.run([*adb, "shell", "wm", "size", "reset"])
        subprocess.run([*adb, "shell", "am", "force-stop", APP])
        if server:
            server.terminate()
        if failures or args.keep:
            print(f"kept: {work}")
        elif sys.exc_info()[0] is None or isinstance(sys.exc_info()[1], SystemExit) and not sys.exc_info()[1].code:
            shutil.rmtree(work)
    sys.exit(1 if failures else 0)


main()
