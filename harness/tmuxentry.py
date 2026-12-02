#!/usr/bin/env python3
"""The checkbox of "Start tmux control mode?" (docs/tmux.md TM159): a
puritty on Xvfb whose shell has an alias for `tmux -CC`, which the tab
cannot tell from any output, so it asks.

- A Space as the box comes up ticks nothing. Ticked, and then shown as
  text, the settings file is not written.
- Asked again, the box is unticked; ticked by a click and started, the file says
  `start = "always"` with the rest of it kept, and the next start is not
  asked about.

Each step's picture is in .harness-work/tmuxentry/.

    harness/tmuxentry.py      (from puritty's devbox, after app/build.sh)
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import pixels  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / ".harness-work" / "tmuxentry"
DISPLAY = ":77"
SOCK = "puritty-entry"
BEFORE = "# mine\n[window]\ncolumns = 110   # wide\nrows = 30\n\n[debug]\nlog = true\n"


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    home = OUT / "home"
    (home / "config" / "puritty").mkdir(parents=True)
    config = home / "config" / "puritty" / "config.toml"
    config.write_text(BEFORE)
    tmux = shutil.which("tmux")
    (home / "shrc").write_text(f"alias t='{tmux} -L {SOCK} -f /dev/null -CC new -A -s s'\nPS1='$ '\n")
    shot = OUT / "shot.ppm"
    xdo = subprocess.run(["nix", "build", "--impure", "--no-link", "--print-out-paths", "-f", str(ROOT / "harness/ime/imes.nix"), "xdotool"],
                         capture_output=True, text=True, check=True).stdout.split()
    xdo = [l for l in xdo if not l.endswith("-man")][0] + "/bin/xdotool"
    env = dict(os.environ, DISPLAY=DISPLAY, FONTCONFIG_FILE=str(pixels.write_fonts_conf()), PURITTY_NO_XIM="1", PURITTY_DPI="96", LANG="C.UTF-8",
               HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), PURITTY_SHOT=str(shot), SHELL="/bin/sh", ENV=str(home / "shrc"))
    for k in ("LC_ALL", "TMUX", "TMUX_PANE"):
        env.pop(k, None)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    def press(*ks):
        subprocess.run([xdo, "key", "--delay", "80", *ks], env=env)
        time.sleep(0.6)

    def run_alias():
        subprocess.run([xdo, "type", "--delay", "30", "t"], env=env)
        press("Return")
        time.sleep(1.5)

    def save(name):
        time.sleep(0.5)
        for _ in range(10):
            try:
                Image.open(shot).save(OUT / f"{name}.png")
                return
            except OSError:
                time.sleep(0.2)
        raise SystemExit(f"no picture for {name}")

    def answers(what):
        return sum(f.read_text(errors="replace").count(f"control mode's start answered: {what}") for f in (home / ".local/state/puritty/logs").glob("*.log"))

    def need(ok, why):
        if not ok:
            raise SystemExit("tmuxentry.py: " + why)

    p = subprocess.Popen([str(ROOT / "app/puritty")], env=env, stdout=subprocess.DEVNULL, stderr=open(OUT / "err.txt", "w"))
    try:
        time.sleep(3)
        wid = subprocess.run([xdo, "search", "--sync", "--class", "puritty"], env=env, capture_output=True, text=True, timeout=20).stdout.split()[0]
        subprocess.run([xdo, "windowfocus", "--sync", wid], env=env)
        time.sleep(0.5)
        run_alias()
        save("1-asked")
        press("space")
        save("2-space-ticks-nothing")
        press("Tab", "space")
        save("3-ticked")
        press("Escape")
        save("4-as-text")
        need(answers("text") == 1, "Esc did not show the output as text")
        need(config.read_text() == BEFORE, "the settings were written for output shown as text")
        # an empty line detaches a -CC client
        press("Return")
        time.sleep(1)
        run_alias()
        save("5-asked-again-unticked")
        # by the mouse, where the pictures show the checkbox; its border's
        # color, the accent, says it is ticked
        w, h = Image.open(shot).size
        x, y = w * 227 // 895, h * 255 // 460
        subprocess.run([xdo, "mousemove", "--window", wid, str(x), str(y)], env=env)
        subprocess.run([xdo, "click", "1"], env=env)
        save("5-clicked")
        need(Image.open(OUT / "5-clicked.png").convert("RGB").getpixel((x - 5, y)) == (0x00, 0x78, 0xD4), "a click did not tick the checkbox")
        press("Return")
        time.sleep(2)
        save("6-started")
        need(answers("start") == 1, "Enter did not start control mode")
        want = BEFORE.rstrip("\n").split("\n")
        got = config.read_text()
        need(all(l in got.split("\n") for l in want) and 'start = "always"' in got and "[tmux]" in got, "the settings file is " + repr(got))
        subprocess.run([tmux, "-L", SOCK, "kill-server"], env=env, stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        run_alias()
        time.sleep(1)
        save("7-started-unasked")
        need(answers("start") == 1 and answers("text") == 1, "asked again with start = always")
        n = subprocess.run([tmux, "-L", SOCK, "list-clients", "-F", "#{client_control_mode}"], env=env, capture_output=True, text=True).stdout.split()
        need(n == ["1"], f"no control mode client the second time: {n}")
    finally:
        p.terminate()
        p.wait()
        subprocess.run([tmux, "-L", SOCK, "kill-server"], env=env, stderr=subprocess.DEVNULL)
        xvfb.terminate()
        xvfb.wait()
    print(config.read_text())
    print("ok; pictures in", OUT)


if __name__ == "__main__":
    main()
