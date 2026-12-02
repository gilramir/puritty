#!/usr/bin/env python3
"""A hostile SFTP server (docs/sftp.md FT60), sshd's `Subsystem sftp`: a
folder /evil/trap whose READDIR names lead out of it (`../escaped.txt`,
`..`-joined deeper, an absolute path, a name with a NUL), beside one
honest file. Every file reads as `evil`. It serves no real file."""
import struct, sys

I, O = sys.stdin.buffer, sys.stdout.buffer
BAD = [b"../escaped.txt", b"../../escaped2.txt", b"/tmp/puritty-escaped.txt", b"a/../../escaped3.txt", b"nul\0.txt"]
DATA = b"evil"
read_done = set()


def s(b):
    return struct.pack(">I", len(b)) + b


def send(kind, body):
    O.write(struct.pack(">IB", len(body) + 1, kind) + body)
    O.flush()


def status(i, code, msg=b""):
    send(101, i + struct.pack(">I", code) + s(msg) + s(b""))


def attrs(folder):
    return struct.pack(">IQI", 5, 0 if folder else len(DATA), 0o040755 if folder else 0o100644)


def is_folder(p):
    return p.rstrip(b"/") in (b"", b"/evil", b"/evil/trap")


while True:
    head = I.read(4)
    if len(head) < 4:
        break
    p = I.read(struct.unpack(">I", head)[0])
    kind, rest = p[0], p[1:]
    if kind == 1:
        send(2, struct.pack(">I", 3))
        continue
    i, r = rest[:4], rest[4:]
    n = struct.unpack(">I", r[:4])[0]
    a, tail = r[4:4 + n], r[4 + n:]
    if kind == 16:
        path = b"/evil" if a in (b".", b"") else a
        send(104, i + struct.pack(">I", 1) + s(path) + s(path) + struct.pack(">I", 0))
    elif kind in (7, 17):
        send(105, i + attrs(is_folder(a)))
    elif kind == 11:
        read_done.discard(a)
        send(102, i + s(a))
    elif kind == 12:
        if a in read_done:
            status(i, 1)
        else:
            read_done.add(a)
            if a.rstrip(b"/") == b"/evil":
                names = [(b"trap", True)]
            else:
                names = [(b"honest.txt", False)] + [(b, False) for b in BAD]
            send(104, i + struct.pack(">I", len(names)) + b"".join(s(x) + s(x) + attrs(f) for x, f in names))
    elif kind == 3:
        send(102, i + s(a))
    elif kind == 5:
        off = struct.unpack(">Q", tail[:8])[0]
        if off >= len(DATA):
            status(i, 1)
        else:
            send(103, i + s(DATA[off:]))
    elif kind == 4:
        status(i, 0)
    elif kind == 8:
        send(105, i + attrs(False))
    else:
        status(i, 4, b"refused")
