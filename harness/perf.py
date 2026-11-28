#!/usr/bin/env python3
"""Holds the core's speed to its recorded numbers (docs/vt-core.md §VC34).

Two kinds of case, each counted in user-space instructions (`perf stat -e
instructions:u`) with address-space randomization off (`setarch -R`), which
makes a count repeat to within a few dozen instructions of a billion:

- **throughput**: `core-bench FILE`, the thirteen inputs of §VC7 fed at 160
  by 50 with the default scrollback. Each also has the time budget of
  `geng-plan.md` §1.4, checked as §VC7 measures it: one untimed run, then the
  least of five times `core-bench` reports.
- **resize**: `core-bench FILE resizes 20 80 50 [BYTES]`, twenty resizes
  between 160 and 80 columns, less `resizes 0`, the feeding alone, so the
  count is the resizes' own. Five inputs (§VC31), with the default limit and
  with none (`unlimited`, as §VC32 compares with Ghostty).

Each case is counted twice: on the plain build, and on the build a release
is, profile-guided (VC54), as `profiled/...` (VC83), whose time is held to
the budget, since the budgets are for the terminal as it ships (`--plain`
holds the plain build's instead). The plain build's inlining is clang's guess, which a
change elsewhere can tip (VC82); the profiled one's is what ships. The
profile is trained afresh each run (`harness/bench/pgo.sh`), and `--plain`
leaves the profiled half out.

The recorded numbers are corpus/perf/baseline.tsv, with each input's
SHA-256: a changed input is an error, not a comparison. A count more than
--tolerance percent above its record (1 for throughput, 3 for a resize
unless told) fails the run, as does a time over its budget. A count more
than that below its record is reported, so that the record can be brought
down with --update and a later loss is not hidden by an earlier gain.

The thirteen throughput inputs are not generated here (vtebench's are a
pty's capture, `probes/throughput/gen-vtebench.py`): they are read from
.harness-work/perf/inputs, which `--inputs DIR` fills from a copy once. The
resize inputs are written by this script, and gitlog.txt is the
throughput one.

  ./harness/bench/build.sh
  ./harness/perf.py                       # everything, plain and profiled
  ./harness/perf.py --plain               # the plain build alone
  ./harness/perf.py --no-times            # counts only, on a busy machine
  ./harness/perf.py -f resize             # cases whose name contains it
  ./harness/perf.py --update              # write the counts as the record
  ./harness/perf.py --inputs DIR          # copy the thirteen inputs in first
  ./harness/perf.py --no-times --cycles   # and the median cycles of five runs
  ./harness/perf.py --against OLD-BENCH   # this build beside another: counts and cycles
  ./harness/perf.py --layouts -f resize/default/long-10000   # is a jump a stack word's?

**--layouts** builds the same core four more times with other C frames
(`-O1`, `-O3`, `-fno-inline-functions`, `-fno-omit-frame-pointer`, through
GENG_CFLAGS) and runs each case named by -f on all five, with
GENG_NURSERY_STATS. The flags change the code's own instructions, so those
are not compared; what the nursery promotes is. All five allocate the same
bytes, so promotions that differ between them are a word left on the stack
that the nursery's conservative scan read as a pointer (geng-lang
`m4-proof-report.md` PR17.1, `m4-roots.md`): a count that moved for that
reason is the layout's, not the code's.

Instructions repeat to the instruction, which is why the record holds them,
but they are not time: a SIMD step reads 16 bytes in an instruction or two,
and wrapping arithmetic made some cases count more and run faster
(docs/vt-core.md §VC52). `--cycles` and `--against` print cycles beside
them, the median of five runs, which move by a few percent run to run.

Times need a quiet machine: do not run it beside the fuzzers or a gate.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "harness/bench/core-bench"
WORK = ROOT / ".harness-work/perf"
# the core built as a release is, with a profile trained on the throughput
# inputs and a shell session fed and resized (harness/bench/pgo.sh,
# vt-core.md VC54, VC84): what ships (VC83)
PROFILED = WORK / "profiled" / "core-bench"
INPUTS = WORK / "inputs"
BASELINE = ROOT / "corpus/perf/baseline.tsv"

# geng-plan.md §1.4's budgets, in ms (vt-core.md §VC7)
BUDGETS = {
    "cup": 56,
    "gitlog": 132,
    "ls": 124,
    "vte-cursor_motion": 28,
    "vte-dense_cells": 28,
    "vte-light_cells": 24,
    "vte-scrolling": 42,
    "vte-scrolling_bottom_region": 37,
    "vte-scrolling_bottom_small_region": 132,
    "vte-scrolling_fullscreen": 45,
    "vte-scrolling_top_region": 223,
    "vte-scrolling_top_small_region": 125,
    "vte-unicode": 25,
}

UNLIMITED = 2000000000


def long_line(rows):
    return b"a" * (160 * rows)


def short_lines(n):
    return b"".join(b"line %06d the quick brown fox jumps over the lazy dog\r\n" % i for i in range(n))


RESIZE_INPUTS = {
    "long-10000": lambda: long_line(10000),
    "long-100000": lambda: long_line(100000),
    "short-10000": lambda: short_lines(10000),
    "short-100000": lambda: short_lines(100000),
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def resize_input(name):
    if name == "gitlog":
        return INPUTS / "gitlog.txt"
    path = WORK / "resize" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(RESIZE_INPUTS[name]())
    return path


def cases():
    """(name, file, core-bench arguments after FILE, budget or None, kind)"""
    out = []
    for name in sorted(BUDGETS):
        out.append((f"throughput/{name}", INPUTS / f"{name}.txt", [], BUDGETS[name], "throughput"))
    for name in ["long-10000", "long-100000", "short-10000", "short-100000", "gitlog"]:
        for limit, extra in [("default", []), ("unlimited", [str(UNLIMITED)])]:
            out.append((f"resize/{limit}/{name}", None, extra, None, "resize"))
    return out


def run(args, memory="12G", env=None):
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={memory}", "-p", "MemorySwapMax=0", "--"] + args
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600, env=env)
    if p.returncode != 0:
        sys.exit(f"perf.py: {' '.join(args)} failed ({p.returncode}):\n{p.stdout}{p.stderr}")
    return p


def counted(file, extra, bench=None, events=("instructions:u",)):
    """One run's counts of `events`, by event name."""
    bench = bench or BENCH
    p = run(["setarch", "-R", "perf", "stat", "-x,", "-e", ",".join(events), str(bench), str(file)] + extra)
    found = {}
    for line in p.stderr.splitlines():
        fields = line.split(",")
        if len(fields) > 2:
            for e in events:
                if fields[2].startswith(e.split(":")[0]) and fields[0].isdigit():
                    found[e] = int(fields[0])
    if len(found) != len(events):
        sys.exit(f"perf.py: no count from perf stat:\n{p.stderr}")
    return found


def instructions(file, extra, bench=None):
    return counted(file, extra, bench)["instructions:u"]


def cycles(file, extra, bench=None, runs=5):
    """The median of `runs` counts of cycles:u: unlike instructions, they
    follow time, a SIMD step's 16 bytes and a stall alike, but move by a few
    percent from run to run."""
    xs = sorted(counted(file, extra, bench, ("cycles:u",))["cycles:u"] for _ in range(runs))
    return xs[len(xs) // 2]


def measured(file, extra, kind, how, bench=None):
    """`how` (instructions or cycles) of a case: a resize's are its twenty
    resizes less the feeding alone."""
    if kind == "throughput":
        return how(file, extra, bench)
    return how(file, ["resizes", "20", "80", "50"] + extra, bench) - how(file, ["resizes", "0", "80", "50"] + extra, bench)


def least_time(file, bench=None, runs=5):
    bench = bench or BENCH
    run([str(bench), str(file)])  # untimed: the clock comes up from idle (§VC7)
    times = []
    for _ in range(runs):
        out = run([str(bench), str(file)]).stdout
        times.append(int(out.split(" in ")[1].split(" ms")[0]))
    return min(times), max(times)


def build_profiled():
    """pgo.sh trains the profile on the throughput inputs and on session.py's
    shell session, fed and resized (VC84), and builds the plain
    core-bench again; then the same core is built with the profile into
    PROFILED. A release is built so (app/release.sh)."""
    print("training the profile and building the profiled core-bench ...", flush=True)
    p = subprocess.run([str(BENCH.parent / "pgo.sh"), str(INPUTS)], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"perf.py: pgo.sh failed:\n{p.stdout}{p.stderr}")
    PROFILED.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CORE_BENCH_OUTPUT=str(PROFILED))
    profile = BENCH.parent / "core-bench.profile"
    p = subprocess.run([str(BENCH.parent / "build.sh"), f"--profile-use={profile}"], env=env, capture_output=True, text=True)
    if p.returncode != 0 or not PROFILED.exists():
        sys.exit(f"perf.py: the profiled build failed:\n{p.stdout}{p.stderr}")


def load_baseline():
    rows = {}
    if BASELINE.exists():
        for line in BASELINE.read_text().splitlines():
            if line.startswith("#") or not line.strip():
                continue
            name, digest, count = line.split("\t")[:3]
            rows[name] = (digest, int(count))
    return rows


def compare(other, filt):
    """Each case on the built core-bench and on `other`: instructions, and
    the median of five counts of cycles, with the change from `other`."""
    print(f"{'case':<46} {'instructions':>24} {'cycles (median of 5)':>26}")
    for name, file, extra, _budget, kind in cases():
        if filt not in name:
            continue
        if kind == "resize":
            file = resize_input(name.split("/")[2])
        i0, i1 = (measured(file, extra, kind, instructions, b) for b in (other, BENCH))
        c0, c1 = (measured(file, extra, kind, cycles, b) for b in (other, BENCH))
        print(f"{name:<46} {i0 / 1e6:>9,.1f} {i1 / 1e6:>9,.1f} {100.0 * (i1 - i0) / i0:>+6.1f}%"
              f" {c0 / 1e6:>9,.1f} {c1 / 1e6:>9,.1f} {100.0 * (c1 - c0) / c0:>+6.1f}%", flush=True)


LAYOUTS = [
    ("as built", None),
    ("-O1", "-O1"),
    ("-O3", "-O3"),
    ("no inlining", "-fno-inline-functions"),
    ("frame pointers", "-fno-omit-frame-pointer"),
]


def layout_benches():
    """core-bench as built, and built again at each other layout, into
    .harness-work/perf/layouts/."""
    benches = []
    for label, flags in LAYOUTS:
        if flags is None:
            benches.append((label, BENCH))
            continue
        out = WORK / "layouts" / flags.strip("-") / "core-bench"
        out.parent.mkdir(parents=True, exist_ok=True)
        print(f"building core-bench with {flags} ...", flush=True)
        env = dict(os.environ, CORE_BENCH_OUTPUT=str(out), GENG_CFLAGS=flags)
        p = subprocess.run([str(BENCH.parent / "build.sh")], env=env, capture_output=True, text=True)
        if p.returncode != 0:
            sys.exit(f"perf.py: building with {flags} failed:\n{p.stdout}{p.stderr}")
        benches.append((label, out))
    return benches


def nursery(bench, file, extra):
    """What GENG_NURSERY_STATS says of one run, by name."""
    stats = WORK / "layouts" / "stats"
    stats.unlink(missing_ok=True)
    run([str(bench), str(file)] + extra, env=dict(os.environ, GENG_NURSERY_STATS=str(stats)))
    found = {}
    for line in stats.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            found[parts[0]] = int(parts[1])
    return found


def layouts(filt):
    """Each case named by `filt` on core-bench at five layouts: what the
    nursery promoted, beside what was allocated, and whether the layouts
    alone moved it."""
    if not filt:
        sys.exit("perf.py: --layouts takes -f, the case or cases to look at")
    chosen = [c for c in cases() if filt in c[0]]
    if not chosen:
        sys.exit(f"perf.py: no case's name contains {filt!r}")
    benches = layout_benches()
    for name, file, extra, _budget, kind in chosen:
        if kind == "resize":
            file = resize_input(name.split("/")[2])
            extra = ["resizes", "20", "80", "50"] + extra
        print(f"\n{name}")
        print(f"  {'layout':<16} {'allocated':>12} {'promoted':>12} {'minors':>7} {'pinned':>7}")
        seen = []
        for label, bench in benches:
            n = nursery(bench, file, extra)
            seen.append(n)
            print(f"  {label:<16} {n.get('allocated_bytes', 0) / 1e6:>10,.1f} M {n.get('promoted_bytes', 0) / 1e6:>10,.1f} M"
                  f" {n.get('minors', 0):>7} {n.get('pinned', 0):>7}", flush=True)
        promoted = [n.get("promoted_bytes", 0) for n in seen]
        allocated = [n.get("allocated_bytes", 0) for n in seen]
        low, high = min(promoted), max(promoted)
        spread = 100.0 * (high - low) / low if low else 0.0
        # -O3 can box a value or two differently: tens of bytes in millions
        same = max(allocated) - min(allocated) <= max(allocated) / 1000
        if same and spread > 2.0:
            print(f"  promoted moves {spread:.0f}% with the layout alone, on the same allocation:"
                  f" a word left on the stack. A count that moved with it is the layout's, not the code's.")
        elif same:
            print(f"  promoted moves {spread:.1f}% with the layout: no stack word of weight here."
                  f" A count that moved is the code's.")
        else:
            print("  the layouts allocate differently, so promotions cannot be compared")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-f", dest="filter", default="", help="only cases whose name contains this")
    ap.add_argument("--update", action="store_true", help="write the counts as the record")
    ap.add_argument("--no-times", action="store_true", help="skip the time budgets")
    ap.add_argument("--inputs", help="copy the thirteen throughput inputs from this directory first")
    ap.add_argument("--tolerance", type=float, help="percent over the record that fails (default 1, resizes 3)")
    ap.add_argument("--cycles", action="store_true", help="also print the median cycles:u of five runs")
    ap.add_argument("--against", metavar="BENCH", help="compare with another core-bench: both builds' instructions and median cycles, no record")
    ap.add_argument("--layouts", action="store_true", help="the -f cases at five C layouts: whether a stack word moves what the nursery promotes")
    ap.add_argument("--plain", action="store_true", help="the plain build alone, not the profiled one too (VC83)")
    a = ap.parse_args()

    if a.inputs:
        INPUTS.mkdir(parents=True, exist_ok=True)
        for name in BUDGETS:
            shutil.copyfile(Path(a.inputs) / f"{name}.txt", INPUTS / f"{name}.txt")
    if not BENCH.exists():
        sys.exit(f"{BENCH} is not built: run {BENCH.parent}/build.sh")
    missing = [n for n in BUDGETS if not (INPUTS / f"{n}.txt").exists()]
    if missing:
        sys.exit(f"perf.py: {INPUTS} lacks {', '.join(missing)}: give --inputs DIR once")

    if a.against:
        return compare(Path(a.against), a.filter)
    if a.layouts:
        return layouts(a.filter)

    base = load_baseline()
    new = dict(base)
    failed, lower = [], []
    # each case on the plain build, its time held to its budget; then on the
    # profiled build, as `profiled/...`, held to a record of its own (VC83)
    # the budgets are for the terminal as it ships, so the profiled build's
    # time is held to them; the plain build's is printed beside its count
    # (VC83), and held to them only under --plain
    runs = [(name, file, extra, budget, kind, BENCH, a.plain) for name, file, extra, budget, kind in cases()]
    if not a.plain:
        runs += [("profiled/" + name, file, extra, budget, kind, PROFILED, True) for name, file, extra, budget, kind in cases()]
    built = False
    for name, file, extra, budget, kind, bench, held in runs:
        if a.filter not in name:
            continue
        if bench == PROFILED and not built:
            build_profiled()
            built = True
        if kind == "resize":
            file = resize_input(name.split("/")[-1])
        digest = sha(file)
        count = measured(file, extra, kind, instructions, bench)
        tol = a.tolerance if a.tolerance is not None else (1.0 if kind == "throughput" else 3.0)
        note = ""
        if name in base and not a.update:
            old_digest, old = base[name]
            if old_digest != digest:
                failed.append(name)
                note = f"  INPUT CHANGED ({old_digest} recorded, {digest} now)"
            else:
                d = 100.0 * (count - old) / old
                note = f"  {d:+.2f}% of {old / 1e6:,.1f} M"
                if d > tol:
                    failed.append(name)
                    note += f"  OVER (+{tol:g}% allowed)"
                elif d < -tol:
                    lower.append(name)
                    note += "  lower: --update to keep it"
        elif name not in base and not a.update:
            note = "  no record"
        line = f"{name:<46} {count / 1e6:>10,.1f} M{note}"
        if a.cycles:
            line += f"   {measured(file, extra, kind, cycles, bench) / 1e6:,.1f} M cycles"
        if budget is not None and not a.no_times:
            lo, hi = least_time(file, bench)
            line += f"   {lo}-{hi} ms" + (f" (budget {budget})" if held else "")
            if held and lo > budget:
                failed.append(name + " (time)")
                line += "  OVER BUDGET"
        print(line, flush=True)
        new[name] = (digest, count)

    if a.update:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        with open(BASELINE, "w") as f:
            f.write("# harness/perf.py's record: case, input SHA-256 (16), instructions:u\n")
            for name in sorted(new):
                f.write(f"{name}\t{new[name][0]}\t{new[name][1]}\n")
        print(f"recorded {BASELINE.relative_to(ROOT)}")
    if lower:
        print(f"{len(lower)} lower than recorded: {', '.join(lower)}")
    if failed:
        print(f"FAILED: {', '.join(failed)}")
        sys.exit(1)
    print("all within the record" + ("" if a.no_times else " and the budgets"))


if __name__ == "__main__":
    main()
