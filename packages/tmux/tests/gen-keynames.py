#!/usr/bin/env python3
"""src/Tmux/KeyNames.geng from ../../../corpus/tmux/*/unknown-keys.txt and
listed-keys.txt (record-keynames.py; puritty docs/tmux.md TM170, TM171):
the key names each tmux does not know, so that puritty sends such a key as
its bytes and not by a name tmux would type out as letters; and the names
`list-keys` prints otherwise (`M-C-a` for `C-M-a` before 3.5), so that a
binding is found by the name tmux printed it with. By version in tenths,
the releases of one tenth joined (a name is listed otherwise when any of
them lists it so; none differ within a tenth).

    gen-keynames.py           write it
    gen-keynames.py --check   fail if what is written is not what the corpus makes
"""
import re, sys
from pathlib import Path

here = Path(__file__).resolve().parent
corpus = here.parent.parent.parent / "corpus" / "tmux"


def tenths(release):
    m = re.match(r"(\d+)\.(\d+)", release)
    return int(m.group(1)) * 10 + int(m.group(2))


def geng(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def gathered(file, read):
    by = {}
    for folder in corpus.iterdir():
        f = folder / file
        if f.exists():
            got = by.setdefault(tenths(folder.name), {})
            for k, v in read(f.read_text()):
                if got.get(k, v) != v:
                    sys.exit(f"gen-keynames.py: {folder.name}: {k} listed as {v} and {got[k]} in one tenth")
                got[k] = v
    groups = []
    for t in sorted(by):
        if groups and groups[-1][1] == by[t]:
            groups[-1][0].append(t)
        else:
            groups.append(([t], by[t]))
    return by, groups


def branches(groups, item):
    out = []
    for i, (ts, d) in enumerate(reversed(groups)):
        items = [item(k, d[k]) for k in sorted(d)]
        body = "[ " + "\n        , ".join(items) + "\n        ]" if items else "[]"
        if i == len(groups) - 1:
            out.append("    else\n        " + body)
        else:
            cond = f"version == 0 || version >= {ts[0]}" if i == 0 else f"version >= {ts[0]}"
            out.append(f"    {'if' if i == 0 else 'else if'} {cond} then\n        " + body)
    return "\n\n".join(out)


by, groups = gathered("unknown-keys.txt", lambda t: [(n, True) for n in t.split()])
# a name `bind` refuses has no binding to find: left out
lby, lgroups = gathered("listed-keys.txt", lambda t: [tuple(l.split("\t")) for l in t.splitlines() if not l.endswith("\t(refused)")])
text = "\n".join([
    "module Tmux.KeyNames exposing (known, listedAs)",
    "",
    "{-| The key names a tmux does not know: given to `send-keys`, it types",
    "such a name out as letters, or sends nothing (corpus/tmux/*/unknown-keys.txt);",
    "and the names `list-keys` prints otherwise (listed-keys.txt). Recorded by",
    "tests/record-keynames.py (puritty docs/tmux.md TM170, TM171); written by",
    "tests/gen-keynames.py; do not edit. -}",
    "",
    "import Tmux.Reason as Reason",
    "",
    "",
    "{-| Whether the tmux of this version in tenths (`#{version}`, 38 for 3.8;",
    "0 when not yet known, read as the newest) knows a key's name. -}",
    "known : Int -> String -> Bool",
    "known version name =",
    "    not (Array.member name (unknownIn version))",
    "",
    "",
    "{-| A key's name as the tmux of this version prints it in `list-keys`,",
    "where a binding of it is found: `C-M-a` is `M-C-a` before 3.5; most",
    "names are printed as they are given. -}",
    "listedAs : Int -> String -> String",
    "listedAs version name =",
    "    Array.findFirst (\\p -> p.key == name) (listedIn version)",
    "        |> Maybe.map (\\found -> found.value.value)",
    "        |> Maybe.withDefault (meant Reason.NotKnown name)",
    "",
    "",
    "unknownIn : Int -> Array String",
    "unknownIn version =",
    branches(groups, lambda k, v: geng(k)),
    "",
    "",
    "listedIn : Int -> Array { key : String, value : String }",
    "listedIn version =",
    branches(lgroups, lambda k, v: "{ key = " + geng(k) + ", value = " + geng(v) + " }"),
    "",
])
import os
target = Path(os.environ.get("KEYNAMES_TO", here.parent / "src" / "Tmux" / "KeyNames.geng"))
if "--check" in sys.argv:
    if not target.exists() or target.read_text() != text:
        sys.exit("src/Tmux/KeyNames.geng is not what corpus/tmux/*/unknown-keys.txt makes: run gen-keynames.py")
    print(f"src/Tmux/KeyNames.geng matches corpus/tmux ({len(by)} versions, {len(groups)} groups, {len(lgroups)} listed)")
else:
    target.write_text(text)
