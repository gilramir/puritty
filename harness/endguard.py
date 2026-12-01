#!/usr/bin/env python3
"""Whether a program in a pane can put a line of its own into a reply to a
command puritty sends (the security review's P6, docs/code-review/16-security.md).

A reply is the lines between tmux's `%begin TIME NUMBER FLAGS` and its
`%end` or `%error` with the same three; puritty's reader (Tmux.Control)
ends the reply at the first such guard. A line in a reply that a program
chose, and that begins `%end`, would end it early when it repeats the
three, and what follows would be read as tmux's own stream. TIME is the
server's clock, FLAGS is 1 for a client's command, and NUMBER counts up,
so a program that prints a few thousand lines covers them.

For each tmux, in the survey's container (as harness/puppet.py runs them),
the program in a pane is only a program: it writes to its terminal and
does not run tmux. It sets, with the escape sequences a terminal takes:

  window_name   ESC k ... ESC \\        (allow-rename on)
  pane_title    OSC 2
  pane_path     OSC 7
  a buffer      OSC 52                  (set-clipboard on)

each to text holding a newline and then a `%end` line; and it prints such
a line on its screen. Then a control-mode client asks for each as puritty
does: `list-windows -F '#{window_name}'`, `list-panes -F '#{pane_title}'`,
`list-panes -F '#{pane_path}'`, `show-buffer`, `capture-pane -p`. Every
reply line beginning `%` is recorded, with what the reply held.

    harness/endguard.py [VERSION ...]   2.7 3.0 3.2 3.4 3.6a 3.8 by default
    harness/endguard.py --all           every release built
"""
import base64
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import puppet  # noqa: E402

DEFAULT = ["2.7", "3.0", "3.2", "3.4", "3.6a", "3.8"]
FORGED = "%end 1700000000 99999 1"

ASKS = [
    ("window_name", "list-windows -t main -F '#{window_name}'"),
    ("pane_title", "list-panes -t main -F '#{pane_title}'"),
    ("pane_path", "list-panes -t main -F '#{pane_path}'"),
    ("show-buffer", "show-buffer"),
    ("capture-pane", "capture-pane -p -t main"),
]


def survey(v):
    tmux = f"/cache/build/{v}/bin/tmux"
    name = f"puritty-endguard-{v}"
    work = Path("/tmp") / f"puritty-endguard-{v}"
    subprocess.run(["rm", "-rf", str(work)])
    (work / "sock").mkdir(parents=True)
    subprocess.run(["podman", "rm", "-f", name], capture_output=True)
    subprocess.run(["podman", "run", "-d", "--name", name, "-v", f"{puppet.CACHE}:/cache:ro", "-v", f"{work / 'sock'}:/sock",
                    "-e", "HOME=/tmp", "-e", "LANG=C.UTF-8", "puritty-tmux-versions", "sleep", "infinity"], check=True, capture_output=True)
    try:
        t = lambda *a: puppet.tmux_in(name, tmux, *a)  # noqa: E731
        t("-f", "/dev/null", "new-session", "-d", "-s", "main", "-n", "sh", "-x", "80", "-y", "24")
        t("set-option", "-g", "default-command", "env PS1='$ ' ENV= sh")
        t("set-option", "-g", "allow-rename", "on")
        t("set-option", "-g", "-w", "automatic-rename", "off")
        t("set-option", "-s", "set-clipboard", "on")
        time.sleep(0.5)
        nl = "\\n"
        b64 = base64.b64encode(("buffer" + "\n" + FORGED + "\n").encode()).decode()
        # `%` doubled: printf's format would take `%e` as a conversion
        f = FORGED.replace("%", "%%")
        script = (
            f"printf '\\033kname{nl}{f}\\033\\\\'; "
            f"printf '\\033]2;title{nl}{f}\\007'; "
            f"printf '\\033]7;file://host/path{nl}{f}\\007'; "
            f"printf '\\033]52;c;{b64}\\007'; "
            f"printf 'screen{nl}{f}{nl}'"
        )
        t("send-keys", "-t", "main", "-l", script)
        t("send-keys", "-t", "main", "Enter")
        time.sleep(1.0)
        commands = "".join(cmd + "\n" for _, cmd in ASKS)
        client = subprocess.run(["podman", "exec", "-i", name, tmux, "-S", "/sock/s", "-C", "attach", "-t", "main"],
                                input=commands, capture_output=True, text=True, timeout=20)
        return replies(client.stdout), rising(client.stdout)
    finally:
        subprocess.run(["podman", "rm", "-f", name], capture_output=True)


def rising(out):
    """Whether the numbers of tmux's own %begin lines rise, each past the
    last: what puritty's reader takes as given (Tmux.Control.line)."""
    numbers = [int(l.split(" ")[2]) for l in out.split("\n") if l.startswith("%begin ") and len(l.split(" ")) == 4]
    return all(b > a for a, b in zip(numbers, numbers[1:])), numbers


def replies(out):
    """Each reply in order: its lines, and those beginning with `%`."""
    found = []
    lines = out.split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith("%begin "):
            guard = lines[i].split(" ")[1:]
            body = []
            i += 1
            while i < len(lines):
                l = lines[i]
                parts = l.split(" ")
                if parts[0] in ("%end", "%error") and parts[1:] == guard:
                    break
                body.append(l)
                i += 1
            found.append(body)
        i += 1
    return found


def main():
    args = sys.argv[1:]
    versions = sorted(p.name for p in (puppet.CACHE / "build").iterdir() if p.is_dir()) if args == ["--all"] else (args or DEFAULT)
    # the first replies are to attaching; ours are the last five
    for v in versions:
        try:
            all_replies, (up, numbers) = survey(v)
            got = all_replies[-len(ASKS):]
        except Exception as e:  # noqa: BLE001
            print(f"{v}: {e}")
            continue
        print(f"{v:6} numbers       {'rise' if up else 'DO NOT RISE'}: {numbers}")
        for (what, _), body in zip(ASKS, got):
            forged = [l for l in body if l.startswith("%")]
            verdict = "a line of the program's begins %: " + " | ".join(forged) if forged else "none"
            print(f"{v:6} {what:13} {verdict}    reply: {' / '.join(body)[:120]!r}")


if __name__ == "__main__":
    main()
