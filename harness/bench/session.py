#!/usr/bin/env python3
"""A shell session as a terminal sees it, for training the profile-guided
build (docs/vt-core.md VC84): prompts in color, directory listings, a log
in color and one in plain ASCII, a compiler's errors whose lines wrap, a full-screen editor drawn
with cursor moves and erases, a pager scrolling inside a region, text in
Korean, Japanese and emoji, tabs, and a progress bar rewritten with CR.
None of it is one of perf.py's measured inputs. Deterministic: the same
bytes every run.

    harness/bench/session.py OUT        writes OUT (about 4 MB)
"""
import random
import sys

R = random.Random(20261128)
ESC = "\x1b"
WORDS = ("terminal render scrollback cursor pane window session buffer glyph "
         "font cluster style palette resize reflow selection paste search "
         "channel transfer folder upload host agent config").split()
CJK = ["한글", "터미널", "화면", "글꼴", "日本語", "端末", "表示", "🙂", "🚀", "✓"]


def sgr(*codes):
    return f"{ESC}[{';'.join(str(c) for c in codes)}m"


def prompt(cwd):
    return f"{sgr(1, 32)}gram@nene{sgr(0)}:{sgr(1, 34)}{cwd}{sgr(0)}$ "


def words(n):
    return " ".join(R.choice(WORDS) for _ in range(n))


def ls_listing(n):
    out = []
    for i in range(n):
        kind = R.choice(["d", "-", "-", "l"])
        name = f"{R.choice(WORDS)}-{i}" + ("" if kind == "d" else R.choice([".geng", ".c", ".md", ".txt"]))
        color = {"d": sgr(1, 34), "-": sgr(0), "l": sgr(1, 36)}[kind]
        out.append(f"{kind}rw-r--r--  1 gram gram {R.randint(0, 99999):>6} Nov 28 {R.randint(0, 23):02}:{R.randint(0, 59):02} {color}{name}{sgr(0)}\r\n")
    return "".join(out)


def git_log(n):
    out = []
    for i in range(n):
        h = "%07x" % R.getrandbits(28)
        out.append(f"{sgr(33)}{h}{sgr(0)} {sgr(1, 36)}(HEAD -> main){sgr(0)} {words(R.randint(4, 14))}\r\n")
    return "".join(out)


def compiler_errors(n):
    out = []
    for i in range(n):
        out.append(f"{sgr(1)}src/{R.choice(WORDS)}.c:{R.randint(1, 4000)}:{R.randint(1, 80)}: {sgr(1, 31)}error:{sgr(0)} {words(R.randint(20, 60))}\r\n")
        out.append(f"    {R.randint(1, 4000)} | {words(R.randint(6, 18))}\r\n")
        out.append(f"      | {sgr(1, 32)}^~~~~{sgr(0)}\r\n")
    return "".join(out)


def editor(frames, rows=48, cols=158):
    out = [f"{ESC}[?1049h{ESC}[H{ESC}[2J"]
    for f in range(frames):
        for r in range(1, rows):
            line = words(R.randint(2, 20))[:cols]
            out.append(f"{ESC}[{r};1H{sgr(2)}{r + f:>4}{sgr(0)} {line}{ESC}[K")
        out.append(f"{ESC}[{rows};1H{sgr(7)} {R.choice(WORDS)}.geng  line {f}, col {R.randint(1, 80)} {ESC}[K{sgr(0)}")
        for _ in range(20):
            out.append(f"{ESC}[{R.randint(1, rows - 1)};{R.randint(6, cols)}H{R.choice('abcdefghij')}")
    out.append(f"{ESC}[?1049l")
    return "".join(out)


def pager(lines, rows=50):
    out = [f"{ESC}[1;{rows - 1}r{ESC}[{rows - 1};1H"]
    for i in range(lines):
        out.append(f"\r\n{words(R.randint(4, 16))}")
        if i % 10 == 0:
            out.append(f"{ESC}7{ESC}[{rows};1H{sgr(7)}--More-- ({i}%){sgr(0)}{ESC}[K{ESC}8")
    out.append(f"{ESC}[r")
    return "".join(out)


def wide_text(n):
    return "".join(" ".join(R.choice(CJK) for _ in range(R.randint(4, 30))) + "\r\n" for _ in range(n))


def tabs(n):
    return "".join("\t".join(R.choice(WORDS) for _ in range(R.randint(3, 8))) + "\r\n" for _ in range(n))


def progress(n):
    out = []
    for i in range(n + 1):
        filled = i * 50 // n
        out.append(f"\r{sgr(32)}{'#' * filled}{sgr(0)}{'.' * (50 - filled)} {i * 100 // n:3}%")
    return "".join(out) + "\r\n"


def plain_log(n):
    # plain ASCII, no attributes: the rows the pages keep as plain runs
    # (VC55), which a resize recuts by their own path
    return "".join(f"[{i:06d}] {words(R.randint(3, 12))}\r\n" for i in range(n))


def main():
    parts = []
    for round_ in range(12):
        cwd = f"~/prj/{R.choice(WORDS)}"
        parts += [prompt(cwd), "ls -l\r\n", ls_listing(120)]
        parts += [prompt(cwd), "git log --oneline\r\n", git_log(400)]
        parts += [prompt(cwd), "make\r\n", compiler_errors(60)]
        parts += [prompt(cwd), "vi notes.md\r\n", editor(8)]
        parts += [prompt(cwd), "less README.md\r\n", pager(600)]
        parts += [prompt(cwd), "cat 한글.txt\r\n", wide_text(150)]
        parts += [prompt(cwd), "column -t data.tsv\r\n", tabs(200)]
        parts += [prompt(cwd), "./download\r\n", progress(200)]
        parts += [prompt(cwd), "cat build.log\r\n", plain_log(1500)]
    data = "".join(parts).encode()
    with open(sys.argv[1], "wb") as f:
        f.write(data)
    print(f"{sys.argv[1]}: {len(data):,} bytes")


if __name__ == "__main__":
    main()
