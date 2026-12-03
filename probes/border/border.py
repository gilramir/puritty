#!/usr/bin/env python3
"""Draw the whole screen's edge, to see where the cells end and the
window's padding begins (docs/renderer.md R36): the outer ring of cells
solid (reverse video), a box-drawing border one cell inside it, and the
size in the middle. Redraws on resize; q quits. `border.py fill` fills
every cell instead."""
import os, signal, sys, termios, tty

fill = len(sys.argv) > 1 and sys.argv[1] == "fill"

def draw(*_):
    c, r = os.get_terminal_size()
    out = ["\x1b[?25l\x1b[H\x1b[2J"]
    for y in range(r):
        out.append(f"\x1b[{y+1};1H")
        for x in range(c):
            edge = y in (0, r - 1) or x in (0, c - 1)
            if fill or edge:
                out.append("\x1b[7m \x1b[27m")
            elif y in (1, r - 2) and x in (1, c - 2):
                out.append("┌" if (y, x) == (1, 1) else "┐" if y == 1 else "└" if x == 1 else "┘")
            elif y in (1, r - 2):
                out.append("─")
            elif x in (1, c - 2):
                out.append("│")
            else:
                out.append(" ")
    msg = f"{c} x {r}"
    out.append(f"\x1b[{r//2+1};{max(1,(c-len(msg))//2+1)}H{msg}")
    sys.stdout.write("".join(out)); sys.stdout.flush()

signal.signal(signal.SIGWINCH, draw)
old = termios.tcgetattr(0)
try:
    tty.setraw(0); draw()
    while os.read(0, 1) not in (b"q", b""):
        pass
finally:
    termios.tcsetattr(0, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[0m\x1b[?25h\x1b[H\x1b[2J"); sys.stdout.flush()
