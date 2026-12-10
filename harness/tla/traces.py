#!/usr/bin/env python3
"""Hold Restore.tla to the code (docs/tla.md TL13): every walk of the real
RestoreMachine that app/tests' RestoreWalks writes must be a behavior of the
spec, as far as the spec can see the files. The spec drifting from the code,
or the code from the spec, is a walk refused.

Each scenario's distinct walks are checked in one TLC run: a module `TV`
over the scenario's MC_ module (Fixed = TRUE) picks a walk `t` and follows
it, `k` the observation reached. The spec's own variables (each process's
pc and the rest) are TLC's to find. Every state reached is dumped, and a walk
is accepted when some state has it at its last observation; one refused is
reported with the first observation the spec cannot reach.

usage: traces.py TLA-STORE-PATH WORK-DIR       (from run.sh)
"""
import collections, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
puritty = os.path.dirname(os.path.dirname(here))
tla_store, work = sys.argv[1], sys.argv[2]

# the explorer's scenarios, by name, to the spec's
SCENARIO = {
    "close2": "close2",
    "close3": "close3",
    "mixed": "mixed",
    "mixedcrash": "mixedcrash",
    "crash": "crash",
    "restore1": "restore1",
    "restore2": "restore2",
    "stray": "stray",
    "close2, giving up": "close2g",
    "close3, giving up": "close3g",
}


def walks():
    """Build RestoreWalks as the app's tests are built, run it, and answer
    its lines."""
    tests = os.path.join(puritty, "app", "tests")
    r = os.environ.get("GENG_LANG", "/home/gram/prj/geng-lang")
    c = os.path.join(r, "vendor/gren-lang/compiler")
    env = dict(os.environ)
    env["PATH"] = os.path.join(r, ".devbox/nix/profile/default/bin") + ":" + env["PATH"]
    env["GENG_BIN"] = os.path.join(c, "geng")
    env["GENG_STD"] = os.path.join(r, "std")
    env["GENG_CORE_PASSES"] = "specialize,foldspec,transient,arraypop,mono,inline,float,floatin,mutual,case,tailcall,inplace,drop,appends"
    out = os.path.join(work, "walks")
    subprocess.run(["node", os.path.join(c, "app"), "make", "RestoreWalks", "--output=" + out],
                   cwd=tests, env=env, check=True, stdout=subprocess.DEVNULL)
    p = subprocess.run(["node", out], env=env, check=True, capture_output=True, text=True)
    return p.stdout.splitlines()


def spec_ids(mc):
    src = open(os.path.join(here, f"MC_{mc}.tla")).read()
    return re.search(r"MCOrder == << (.*?) >>", src).group(1).replace(" ", "").split(",")


def mapped(states, order, scenario_ids):
    """A walk's observations as TLA+ values. An id the code drew for a new
    window is the first of the spec's ids no window or saved state has."""
    fresh = [i for i in order if i not in scenario_ids]
    names = {}
    out = []
    for st in states:
        seen = {}
        for part in st.split("|") if st else []:
            cid, rest = part.split(":")
            bits, h = rest.split(",")
            if cid not in names:
                if cid in order:
                    names[cid] = cid
                else:
                    if not fresh:
                        raise SystemExit(f"a walk draws more ids than the spec has: {st}")
                    names[cid] = fresh.pop(0)
            seen[names[cid]] = (bits[0] == "1", bits[1] == "1", h)
        fields = []
        for i in order:
            t, l, h = seen.get(i, (False, False, "none"))
            fields.append(f"({i} :> [t |-> {str(t).upper()}, l |-> {str(l).upper()}, h |-> {'None' if h == 'none' else h}])")
        out.append("(" + " @@ ".join(fields) + ")")
    return "<< " + ", ".join(out) + " >>"


def scenario_ids(mc):
    """The ids a scenario's windows and saved states have from the start."""
    src = open(os.path.join(here, f"MC_{mc}.tla")).read()
    win = set(re.findall(r"\b([a-d])\b", re.search(r"MCWinOf == (.*)", src).group(1)))
    dead = set(re.findall(r"\b([a-d])\b", re.search(r"MCDead == (.*)", src).group(1)))
    return win | dead


def check(mc, ws):
    d = os.path.join(work, f"traces.{mc}")
    os.makedirs(os.path.join(d, "jtmp"), exist_ok=True)
    for f in os.listdir(here):
        if f.endswith(".tla") and (not f.startswith("MC_") or f == f"MC_{mc}.tla"):
            open(os.path.join(d, f), "w").write(open(os.path.join(here, f)).read())
    order, ids = spec_ids(mc), scenario_ids(mc)
    seqs = [mapped(w.split(";"), order, ids) for w in ws]
    open(os.path.join(d, "TV.tla"), "w").write(
        f"---- MODULE TV ----\nEXTENDS MC_{mc}, TLC\nVARIABLES t, k\n"
        "Walks == <<\n  " + ",\n  ".join(seqs) + "\n>>\n"
        """Obs == [i \\in Ids |-> [t |-> toml[i], l |-> path[i] # 0,
                        h |-> IF path[i] # 0 THEN holder[path[i]] ELSE None]]
TVInit == t \\in 1..Len(Walks) /\\ k = 1 /\\ Init /\\ Obs = Walks[t][1]
TVNext == /\\ Next
          /\\ UNCHANGED t
          /\\ \\/ k' = k /\\ Obs' = Walks[t][k]
             \\/ k < Len(Walks[t]) /\\ k' = k + 1 /\\ Obs' = Walks[t][k + 1]
TVSpec == TVInit /\\ [][TVNext]_<<vars, t, k>>
====
""")
    cfg = open(os.path.join(here, f"MC_{mc}.cfg")).read()
    cfg = cfg.replace("SPECIFICATION Spec", "SPECIFICATION TVSpec").replace("Fixed = FALSE", "Fixed = TRUE")
    cfg = re.sub(r"\n(INVARIANTS?|PROPERTIES)[^\n]*", "", cfg)
    open(os.path.join(d, "TV.cfg"), "w").write(cfg)
    java = os.path.join(tla_store, "bin", "tlc")
    jre = open(java).read().split('exec "')[1].split('"')[0]
    jar = os.path.join(tla_store, "share", "java", "tla2tools.jar")
    p = subprocess.run([jre, "-XX:+UseParallelGC", f"-Djava.io.tmpdir={d}/jtmp", "-cp", jar, "tlc2.TLC",
                        "-deadlock", "-workers", "auto", "-metadir", f"{d}/states", "-dump", f"{d}/reached",
                        "-config", "TV.cfg", "TV.tla"], cwd=d, capture_output=True, text=True)
    open(os.path.join(d, "out.txt"), "w").write(p.stdout + p.stderr)
    if "Model checking completed. No error has been found" not in p.stdout:
        raise SystemExit(f"TLC failed on {mc}: {d}/out.txt")
    far = collections.defaultdict(int)
    dump = open(f"{d}/reached.dump").read()
    for state in dump.split("\nState ")[1:]:
        tv = re.search(r"/\\ t = (\d+)", state)
        kv = re.search(r"/\\ k = (\d+)", state)
        if tv and kv:
            far[int(tv.group(1))] = max(far[int(tv.group(1))], int(kv.group(1)))
    refused = []
    for n, w in enumerate(ws, 1):
        length = len(w.split(";"))
        if far[n] < length:
            refused.append((n, far[n], length, w.split(";")[far[n]]))
    return refused, d


def main():
    by = collections.OrderedDict()
    for line in walks():
        name, states = line.split("\t")
        by.setdefault(SCENARIO[name], [])
        if states not in by[SCENARIO[name]]:
            by[SCENARIO[name]].append(states)
    status = 0
    for mc, ws in by.items():
        refused, d = check(mc, ws)
        if refused:
            status = 1
            print(f"{'traces ' + mc:<18} {len(refused)} of {len(ws)} walks refused  ({d})")
            for n, k, length, obs in refused[:3]:
                print(f"    walk {n}: the spec follows {k} of {length} observations; it cannot reach {obs}")
        else:
            print(f"{'traces ' + mc:<18} {len(ws)} walks, all the spec's")
    sys.exit(status)


main()
