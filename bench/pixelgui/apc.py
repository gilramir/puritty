#!/usr/bin/env python3
"""apc.py DIR: what a recorded PixelGUI run (drive.py) sent: kitty commands by kind,
bytes by kind, and frames (one per ?2026h..l) with their sizes and times."""
import re, sys
from collections import Counter
d = sys.argv[1]
o = open(d + "/rec.out", "rb").read()
APC = re.compile(rb"\x1b_G([^;\x1b]*)(?:;([^\x1b]*))?\x1b\\")
kinds, kbytes = Counter(), Counter()
for m in APC.finditer(o):
    keys = dict(kv.split(b"=", 1) for kv in m.group(1).split(b",") if b"=" in kv)
    if b"m" in keys and keys.get(b"a") is None and keys.get(b"t") is None and keys.get(b"s") is None:
        k = ("chunk",)
    else:
        k = (keys.get(b"a", b"t").decode(), "t=" + keys.get(b"t", b"d").decode(), "o=" + keys.get(b"o", b"-").decode(),
             "U" if b"U" in keys else "", "N" if b"N" in keys else "", "d=" + keys.get(b"d", b"").decode())
    kinds[k] += 1; kbytes[k] += m.end() - m.start()
total = len(o)
print(f"total {total:,} bytes, kitty APC {sum(kbytes.values()):,}")
for k, v in kinds.most_common(): print(f"  {v:6} x {' '.join(x for x in k if x)}: {kbytes[k]:,} bytes")
frames = [(m.start(), m.end()) for m in re.finditer(rb"\x1b\[\?2026h.*?\x1b\[\?2026l", o, re.S)]
sizes = [e - s for s, e in frames]
if sizes:
    sizes_s = sorted(sizes)
    print(f"frames {len(sizes)}: median {sizes_s[len(sizes)//2]:,} B, max {max(sizes):,} B, sum {sum(sizes):,} B")
rest = re.sub(rb"\x1b_G[^\x1b]*\x1b\\", b"", o)
print("non-graphics bytes", len(rest))
