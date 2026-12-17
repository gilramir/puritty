#!/usr/bin/env python3
"""rec.py PREFIX CMD...: run CMD on a new pty, relaying this terminal's
input and output, and record what CMD writes (PREFIX.out), what reaches
it (PREFIX.in) and a timeline (PREFIX.tl: seconds, o|i, bytes)."""
import fcntl, os, pty, select, signal, struct, sys, termios, time, tty

prefix, cmd = sys.argv[1], sys.argv[2:]
def winsz(fd):
    return fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8)
size = winsz(0)
pid, m = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
fcntl.ioctl(m, termios.TIOCSWINSZ, size)
def on_winch(*_):
    fcntl.ioctl(m, termios.TIOCSWINSZ, winsz(0))
    os.kill(pid, signal.SIGWINCH)
signal.signal(signal.SIGWINCH, on_winch)
saved = termios.tcgetattr(0)
tty.setraw(0)
out, inp, tl = open(prefix + ".out", "wb"), open(prefix + ".in", "wb"), open(prefix + ".tl", "w")
t0 = time.monotonic()
try:
    while True:
        try:
            r, _, _ = select.select([0, m], [], [])
        except InterruptedError:
            continue
        if m in r:
            try:
                b = os.read(m, 1 << 16)
            except OSError:
                break
            if not b:
                break
            out.write(b); tl.write(f"{time.monotonic()-t0:.4f} o {len(b)}\n")
            os.write(1, b)
        if 0 in r:
            b = os.read(0, 1 << 16)
            if not b:
                break
            inp.write(b); tl.write(f"{time.monotonic()-t0:.4f} i {len(b)}\n")
            os.write(m, b)
finally:
    termios.tcsetattr(0, termios.TCSADRAIN, saved)
    for f in (out, inp, tl):
        f.close()
    os.waitpid(pid, 0)
