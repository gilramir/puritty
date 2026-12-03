#!/usr/bin/env python3
"""Claude Code's state from inside tmux (docs/tmux.md TM163), on Xvfb with
a real tmux -CC: assets/claude-code/puritty-status.sh run in a pane as
Claude Code's hooks run it, with the pane's TMUX_PANE and no terminal of
its own (setsid, stdin a pipe). Ctrl+Shift+T under -CC makes a tmux
window, so the last steps show a mark staying on a window not shown.

    harness/tmuxagent.py [TMUX]      (from puritty's devbox, after app/build.sh)

Held to: the hook's report reaching the pane in another tmux window; that
window's tab marked, and the attention the log says was asked for it; the
marks of working, waiting and done; SessionEnd's clear. Pictures in
.harness-work/tmuxagent/.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import hosts  # noqa: E402
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxagent"
DISPLAY = ":77"
SOCK = "puritty-agent"
HOOK = ROOT / "assets" / "claude-code" / "puritty-status.sh"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    (home / "config" / "puritty" / "config.toml").write_text(
        f'[window]\ncolumns = 122\nrows = 34\n\n[tmux]\nstart = "always"\n\n[debug]\nlog = true\n\n[program]\ncommand = ["sh", "{home}/run.sh"]\n')
    tmux = sys.argv[1] if len(sys.argv) > 1 else shutil.which("tmux")
    hosts.XDO = hosts.xdotool()
    shot = OUT / "shot.ppm"
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh")
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)
    # the hook's `tmux` the server's own, as it is for a user: another
    # version's client is refused by the server
    env["PATH"] = str(Path(tmux).resolve().parent) + os.pathsep + env["PATH"]

    def tm(*a):
        return subprocess.run([tmux, "-L", SOCK, *a], env=env, capture_output=True, text=True).stdout.rstrip("\n")

    tm("kill-server")
    time.sleep(0.3)
    subprocess.run([tmux, "-L", SOCK, "-f", "/dev/null", "new-session", "-d", "-s", "work", "-n", "edit", "-x", "122", "-y", "33"], env=env, check=True)
    tm("new-window", "-d", "-t", "work:1", "-n", "agent")
    (home / "run.sh").write_text(f"exec {tmux} -L {SOCK} -CC attach -t work\n")
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    wrong = []

    def need(ok, why):
        print("ok  " if ok else "FAIL", why, flush=True)
        if not ok:
            wrong.append(why)

    def hook(event):
        # as Claude Code runs a hook: no terminal, its input a pipe
        tm("send-keys", "-t", "work:1", f"echo '{{}}' | setsid sh {HOOK} {event}; clear", "Enter")
        time.sleep(1.2)

    def save(name):
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)

    def asked():
        return sum(f.read_text(errors="replace").count(": attention asked") for f in (home / ".local/state/puritty/logs").glob("*.log"))

    p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
    try:
        time.sleep(4)
        wid = subprocess.run([hosts.XDO, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([hosts.XDO, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        save("01-none")
        hook("UserPromptSubmit")
        save("02-working")
        before = asked()
        hook("PermissionRequest")
        save("03-waiting")
        need(asked() == before + 1, f"waiting in another tmux window asks for attention ({asked() - before})")
        # Ctrl+Shift+J goes to it (TM166), and from there, nothing else
        # waiting, it says so and stays
        subprocess.run([hosts.XDO, "key", "ctrl+shift+j"], env=env)
        time.sleep(1)
        shown = tm("list-clients", "-F", "#{window_name}")
        need(shown == "agent", f"Ctrl+Shift+J goes to the pane waiting ({shown})")
        subprocess.run([hosts.XDO, "key", "ctrl+shift+j"], env=env)
        time.sleep(1)
        save("03b-nothing-else")
        need(tm("list-clients", "-F", "#{window_name}") == "agent", "and stays there when nothing else waits")
        subprocess.run([hosts.XDO, "key", "ctrl+b", "0"], env=env)
        time.sleep(1)
        hook("PostToolUse")
        hook("Stop")
        save("04-done")
        need(asked() == before + 2, f"and so does done ({asked() - before})")
        # the window with the report shown: what it says is the tab's
        subprocess.run([hosts.XDO, "key", "ctrl+b", "1"], env=env)
        time.sleep(1)
        save("05-shown")
        # two panes: the reporting one's mark in its top right cell
        tm("split-window", "-h", "-d", "-t", "work:1")
        time.sleep(1)
        hook("PermissionRequest")
        save("05b-badge")
        # titles on the borders carry the mark instead
        tm("set", "-w", "-t", "work:1", "pane-border-status", "top")
        time.sleep(1.5)
        save("05c-title")
        tm("set", "-w", "-t", "work:1", "pane-border-status", "off")
        time.sleep(1)
        hook("SessionEnd")
        save("06-cleared")
        # a new tmux window shown: the mark stays on the one reporting
        hook("UserPromptSubmit")
        subprocess.run([hosts.XDO, "key", "ctrl+shift+t"], env=env)
        time.sleep(2)
        save("07-other-tab")
        subprocess.run([hosts.XDO, "key", "ctrl+Prior"], env=env)
        time.sleep(1)
        hook("Stop")
        save("08-back")
    finally:
        p.terminate()
        p.wait()
        tm("kill-server")
        xvfb.terminate()
        xvfb.wait()
    print("look at the pictures: the tab marks are not read here")
    print("FAIL" if wrong else "ok", OUT)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
