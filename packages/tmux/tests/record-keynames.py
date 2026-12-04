#!/usr/bin/env python3
"""corpus/tmux/<release>/unknown-keys.txt: the key names puritty can send
that a tmux release does not know (puritty docs/tmux.md TM170); and
listed-keys.txt: each name that `list-keys` prints otherwise,
bound in a table of its own (`M-C-a` for `C-M-a` before 3.5), a name and
its printed form a line, tab between (TM171). Each name
is given to `send-keys` in a pane whose program records what it reads; a
name the release does not know reaches the program as its own letters
(`S-BSpace` typed out, 3.2 to 3.4) or as nothing (2.7 to 3.1), and is
listed. The names are every chord `TmuxKeys.keyName` makes: the named keys
with C-, M-, C-M- and S-, BTab with C- and M-, the printable characters
with C-, M- and C-M-, the letters with C-S- and C-M-S-, and Space's.

    record-keynames.py [BUILDS]   BUILDS: a folder of <release>/bin/tmux,
                                  ~/.cache/puritty/tmux/build by default
"""
import os, string, subprocess, sys, tempfile, time
from pathlib import Path

here = Path(__file__).resolve().parent
corpus = here.parent.parent.parent / "corpus" / "tmux"


def names():
    bases = [f"F{i}" for i in range(1, 13)] + "Up Down Left Right Home End PPage NPage IC DC Tab Enter KPEnter Escape BSpace".split()
    out = []
    for lead in ["", "C-", "M-", "C-M-"]:
        for s in ["", "S-"]:
            out += [lead + s + b for b in bases]
        out.append(lead + "BTab")
        if lead:
            out.append(lead + "Space")
    for c in string.printable[:95]:
        if c != " ":
            out += ["C-" + c, "C-M-" + c, "M-" + c]
    for c in string.ascii_lowercase:
        out += ["C-S-" + c, "C-M-S-" + c]
    out.append("S-Space")
    return out


def unknown(tmux):
    every = names()
    with tempfile.TemporaryDirectory() as d:
        got = Path(d) / "read"
        sock = ["-L", "puritty-keynames"]
        subprocess.run([tmux, *sock, "-f", "/dev/null", "new", "-d", "-s", "x", "-x", "80", "-y", "24",
                        f"stty raw -echo; cat > {got}"], check=True)
        time.sleep(0.5)
        for i, n in enumerate(every):
            # a trailing `;` in an argument ends the command: escaped, the
            # name is given whole, as puritty's quoted one is
            subprocess.run([tmux, *sock, "send-keys", "-t", "x", n[:-1] + "\\;" if n.endswith(";") else n])
            subprocess.run([tmux, *sock, "send-keys", "-t", "x", "-l", f"\x01{i}\x02"])
        time.sleep(1)
        subprocess.run([tmux, *sock, "kill-server"])
        data = got.read_bytes()
    bad, at = [], 0
    for i, n in enumerate(every):
        mark = f"\x01{i}\x02".encode()
        j = data.find(mark, at)
        if j < 0:
            sys.exit(f"record-keynames.py: {tmux}: the marker after {n} never came")
        # nothing, or the name's letters, alone or after a byte tmux puts
        # first (ESC for `C-M-Escape` on 3.8)
        if data[at:j] == b"" or n.encode() in data[at:j]:
            bad.append(n)
        at = j + len(mark)
    return bad


def read_key(line):
    """A list-keys line's key, unquoted as Tmux.Customize.listedBinding
    reads it: '...', "..." with backslashes, or a word with backslashes."""
    words = line.split(" ")
    i = 1
    while True:
        while words[i] == "":
            i += 1
        if words[i] == "-r":
            i += 1
        elif words[i] == "-T":
            i += 2
        else:
            break
    rest = " ".join(words[i:])
    if rest[0] in "'\"" and (len(rest) == 1 or rest[1] == " "):
        return rest[0]
    out, j = [], 0
    if rest[0] in "'\"":
        q, j = rest[0], 1
        while rest[j] != q:
            if q == '"' and rest[j] == "\\":
                j += 1
            out.append(rest[j]); j += 1
    else:
        while j < len(rest) and rest[j] != " ":
            if rest[j] == "\\":
                j += 1
            out.append(rest[j]); j += 1
    return "".join(out)


def listed(tmux, every, bad):
    """Each known name `list-keys` prints otherwise: (name, printed)."""
    sock = [tmux, "-L", "puritty-keynames", "-f", "/dev/null"]
    subprocess.run([*sock, "new", "-d", "-s", "x"], check=True)
    out = []
    for n in every:
        # every name, those send-keys cannot give a pane too: tmux binds
        # them, and runs their bindings from `send-keys -K` (TM171)
        # a trailing `;` would end the command
        arg = n[:-1] + "\\;" if n.endswith(";") else n
        r = subprocess.run([*sock, "bind", "-T", "probe", arg, "display-message", "MARK"], capture_output=True, text=True)
        if r.returncode != 0:
            out.append((n, "(refused)"))
            continue
        # all of them, as puritty reads them: 3.7's `list-keys -T probe`
        # leaves out a table made after it started
        lines = subprocess.run([*sock, "list-keys"], capture_output=True, text=True).stdout.splitlines()
        subprocess.run([*sock, "unbind", "-a", "-T", "probe"], capture_output=True)
        printed = [read_key(l) for l in lines if l.endswith(" display-message MARK")]
        shown = printed[0] if printed else "(none)"
        if shown != n:
            out.append((n, shown))
    subprocess.run([*sock, "kill-server"])
    return out


def main():
    builds = Path(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.cache/puritty/tmux/build"))
    for release in sorted(p.name for p in corpus.iterdir() if (p / "commands.txt").exists() and (builds / p.name / "bin" / "tmux").exists()):
        tmux = str(builds / release / "bin" / "tmux")
        bad = unknown(tmux)
        (corpus / release / "unknown-keys.txt").write_text("".join(n + "\n" for n in bad))
        shown = listed(tmux, names(), set())
        (corpus / release / "listed-keys.txt").write_text("".join(f"{n}\t{p}\n" for n, p in shown))
        print(release, len(bad), len(shown))


if __name__ == "__main__":
    main()
