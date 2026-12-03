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

    harness/fileviewhost.py            (from puritty's devbox, after app/build.sh)
    harness/fileviewhost.py --openssh  the tab's ssh OpenSSH's, the file view
                                       through its ControlMaster (FT31)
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
    client = "openssh" if "--openssh" in sys.argv else "built-in"
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    home = OUT / "home"
    there = OUT / "host"
    # this computer's side
    (home / "local dir" / "deeper").mkdir(parents=True)
    (home / "local dir" / "deeper" / "x.txt").write_text("x\n")
    (home / "notes.txt").write_text("notes\n")
    (home / "keep.txt").write_text("keep\n")
    (home / "updir" / "inner").mkdir(parents=True)
    (home / "updir" / "inner" / "deep.txt").write_text("deep\n")
    # the host's
    (there / "gone dir" / "sub").mkdir(parents=True)
    (there / "gone dir" / "a.txt").write_text("a\n")
    (there / "gone dir" / "sub" / "b.txt").write_text("b\n")
    (there / "old name.txt").write_text("old\n")
    (there / "index.html").write_text("<p>\n")
    (there / "stays").mkdir()
    (there / "downdir" / "sub").mkdir(parents=True)
    (there / "downdir" / "sub" / "c.txt").write_text("c\n")
    (there / "moveme.txt").write_text("move me\n")
    import random
    (there / "big.bin").write_bytes(random.Random(57).randbytes(30 << 20))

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
        f'[hosts.test]\nhost = "127.0.0.1"\nport = {server.port}\nuser = "{getpass.getuser()}"\nidentity = "{keys["ed"]}"\nclient = "{client}"\n'
        f"command = {toml_text(f'sh -c {chr(39)}{osc7}; exec sh{chr(39)}')}\n"
        "\n[debug]\nlog = true\n")
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96",
               LANG="C.UTF-8", HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh",
               USER=getpass.getuser())
    env.pop("SSH_AUTH_SOCK", None)
    env.pop("LC_ALL", None)
    if client == "openssh":
        # OpenSSH reads the user's own ~/.ssh, not $HOME's: a wrapper first on
        # PATH gives it a config of the harness's, as drop.py's does; the
        # master's socket in a folder of its own
        import tempfile
        bindir = home / "bin"
        bindir.mkdir()
        conf = home / "ssh_config"
        conf.write_text(f"Host *\n    UserKnownHostsFile {kh}\n    StrictHostKeyChecking yes\n    IdentitiesOnly yes\n")
        (bindir / "ssh").write_text(f'#!/bin/sh\nexec {shutil.which("ssh")} -F {conf} "$@"\n')
        (bindir / "ssh").chmod(0o755)
        env = dict(env, PATH=f"{bindir}:{env['PATH']}", XDG_RUNTIME_DIR=tempfile.mkdtemp(prefix="fvh-"))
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
        # the host's folder bookmarked, kept in the host's table (FT63)
        press("ctrl+d")
        save("01a-bookmarked", 1.0)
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
        # what the folder holds, walked on the host (FT61)
        save("04-delete-box", 1.2)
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
        press("F8")
        # what the folder holds, counted on this computer (FT61)
        save("08a-local-delete-box", 1.0)
        press("Return")
        press("Escape", "F7")
        typ("made locally")
        press("Return")
        save("08-local-done", 1.0)
        # copies to the host: a file, a folder of folders
        press("Escape")
        typ("keep")
        press("F5")
        save("09-copy-box")
        # Tab completes the host's path from its folders (FT62), and the box
        # is asked again as it was
        press("ctrl+a")
        typ(f"{there}/dow")
        press("Tab")
        save("09a-completed", 1.0)
        press("Escape", "F5")
        press("Return")
        save("10-copied", 1.5)
        press("Escape")
        typ("updir")
        press("F5", "Return")
        time.sleep(1.5)
        # the same file again: the question, answered keep both
        press("Escape")
        typ("keep")
        press("F5", "Return")
        save("11-conflict", 1.5)
        press("k")
        save("12-kept-both", 1.5)
        # copies from the host: a file, a folder; a move
        press("Escape", "Tab", "Escape")
        typ("index")
        press("F5", "Return")
        time.sleep(1.5)
        press("Escape")
        typ("downdir")
        press("F5", "Return")
        time.sleep(1.5)
        press("Escape")
        typ("moveme")
        press("F6", "Return")
        save("13-moved", 1.5)
        # a big one, its progress
        press("Escape")
        typ("big")
        press("F5", "Return")
        save("14-progress", 0.3)
        time.sleep(8)
        save("15-big-done")
        # the file view a tab of its own (step 3): the tab before, its ssh
        # tab's terminal; the tab after, the files again; Ctrl+Shift+E the
        # same; the file tab closed alone, and opened again
        press("ctrl+Prior")
        save("16-terminal-tab")
        press("ctrl+Next")
        save("17-files-tab")
        press("ctrl+shift+e")
        save("18-terminal-by-key")
        press("ctrl+shift+e")
        press("ctrl+shift+w")
        save("19-files-closed", 1.0)
        press("ctrl+shift+e")
        save("20-opened-again", 1.5)
        # boxes and the menu over the file tab (FT58), its mark at 85,710
        def click(x, y, button):
            subprocess.run([xdo, "mousemove", "--window", wid, str(x), str(y)], env=env)
            time.sleep(0.3)
            subprocess.run([xdo, "click", str(button)], env=env)
            time.sleep(0.9)

        def logged():
            return sum(f.read_text(errors="replace").count("the file view closed") for f in (home / ".local/state/puritty/logs").glob("*.log"))

        # Xvfb has no window manager, so poke.c sends WM_DELETE_WINDOW
        poke = OUT / "poke"
        flags = subprocess.run(["pkg-config", "--cflags", "--libs", "xcb"], capture_output=True, text=True, check=True).stdout.split()
        subprocess.run(["cc", "-O2", "-o", str(poke), str(ROOT / "probes/geng/x11/poke.c"), *flags], check=True)

        def close_window():
            title = subprocess.run([xdo, "getwindowname", wid], env=env, capture_output=True, text=True).stdout.strip()
            subprocess.run([str(poke), title, "close"], env=env, check=True)

        def questions():
            return sum(f.read_text(errors="replace").count("question shown") for f in (home / ".local/state/puritty/logs").glob("*.log"))

        # an OpenSSH tab's ssh is an idle shell to TB7: its window closes
        # unasked, so the question is puritty's own ssh's
        if client == "built-in":
            # the window's close button: the question over the file tab, Esc no
            close_window()
            save("21-close-window", 1.0)
            asked = any("question shown" in f.read_text(errors="replace") for f in (home / ".local/state/puritty/logs").glob("*.log"))
            assert asked and p.poll() is None, "the window's close button did not ask"
            press("Escape")
            assert p.poll() is None, "Esc at the close question closed the window"
        # a rename's box has the keys, and the view none of them
        press("ctrl+shift+r")
        typ("jpgy")
        save("22-rename-tab")
        press("Return")
        save("23-renamed-tab")
        # the menu's item closes the file tab alone
        before = logged()
        click(85, 710, 3)
        save("24-menu")
        press(*["Down"] * 6)
        save("25-menu-close-marked")
        press("Return")
        save("26-closed-by-menu", 1.0)
        assert logged() == before + 1, "Close this tab did not close the file tab"
        assert p.poll() is None, "Close this tab closed the window"
        # a middle click closes it too
        press("ctrl+shift+e")
        time.sleep(1.5)
        click(85, 710, 2)
        save("27-closed-by-middle", 1.0)
        assert logged() == before + 2, "a middle click did not close the file tab"
        # a copy asking its question is under way: not closed, and said
        press("ctrl+shift+e")
        time.sleep(1.5)
        press("Tab")
        typ("keep")
        press("F5", "Return")
        time.sleep(1.5)
        press("ctrl+shift+w")
        save("28-busy", 0.5)
        assert logged() == before + 2, "the file tab was closed while a copy was under way"
        # the window, and the ssh tab, closed meanwhile: asked, with either
        # ssh (FT59); Esc keeps them
        shown = questions()
        close_window()
        save("29-close-window-copying", 1.0)
        assert p.poll() is None and questions() == shown + 1, "the window's close did not ask while a copy was under way"
        press("Escape")
        press("ctrl+Prior")
        press("ctrl+shift+w")
        save("30-close-tab-copying", 1.0)
        assert p.poll() is None, "the ssh tab closed unasked while a copy was under way"
        press("Escape")
        press("ctrl+Next")
        press("Escape")
    finally:
        p.terminate()
        p.wait()
        xvfb.terminate()
        xvfb.wait()
        server.stop()
    host = tree(there)
    local = [l for l in tree(home) if not l.strip().startswith(("config", ".ssh", ".local", "bin", "ssh_config"))]
    print("the host's folder:")
    print("\n".join(host))
    print("this computer's:")
    print("\n".join(local))
    want_host = ["  big.bin", "  downdir/", "  downdir/sub/", "  downdir/sub/c.txt", "  index.html", "  keep (2).txt", "  keep.txt", "  made here/",
                 "  new name.txt", "  stays/", "  updir/", "  updir/inner/", "  updir/inner/deep.txt"]
    want_local = ["  big.bin", "  downdir/", "  downdir/sub/", "  downdir/sub/c.txt", "  index.html", "  keep.txt", "  made locally/", "  moveme.txt",
                  "  renamed notes.txt", "  updir/", "  updir/inner/", "  updir/inner/deep.txt"]
    bad = []
    if host != want_host:
        bad.append(f"the host's folder should hold {want_host}")
    if local != want_local:
        bad.append(f"this computer's should hold {want_local}")
    for a, b in [(home / "keep.txt", there / "keep.txt"), (home / "keep.txt", there / "keep (2).txt"),
                 (home / "updir/inner/deep.txt", there / "updir/inner/deep.txt"), (there / "index.html", home / "index.html"),
                 (there / "downdir/sub/c.txt", home / "downdir/sub/c.txt"), (there / "big.bin", home / "big.bin")]:
        if not (a.exists() and b.exists() and a.read_bytes() == b.read_bytes()):
            bad.append(f"{b} should hold {a}'s bytes")
    if (home / "moveme.txt").exists() and (home / "moveme.txt").read_text() != "move me\n":
        bad.append("moveme.txt moved with other bytes")
    if (there / "big.bin").exists() and (home / "big.bin").exists() and int((there / "big.bin").stat().st_mtime) != int((home / "big.bin").stat().st_mtime):
        # to the second, as SFTP carries it
        bad.append("big.bin's time was not kept")
    conf = (home / "config" / "puritty" / "config.toml").read_text()
    if f"bookmarks = [{toml_text(str(there))}]" not in conf:
        bad.append(f"the host's table should keep the bookmark: {conf}")
    err = (OUT / "err.txt").read_text()
    if err.strip():
        print("stderr:", err[:2000])
    print(f"pictures in {OUT}")
    if bad:
        raise SystemExit("fileviewhost.py: " + "; ".join(bad))
    print("ok")


if __name__ == "__main__":
    main()
