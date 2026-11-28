#!/usr/bin/env python3
"""The terminal updated in place (docs/vt-core.md VC81): the core's bench
built with GENG_INPLACE_REPORT, and each function corpus/checks/inplace.txt
names held to a fresh result. A function on `feed`'s path whose result is
not fresh makes every feed copy the whole terminal, which no test sees and
only perf.py's counts show; 7861f47 doubled vte-scrolling's so, and it was
found five days later. This fails the day it lands.

    scripts/inplace.py          (from puritty's devbox)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINS = ROOT / "corpus" / "checks" / "inplace.txt"


def main() -> int:
    pins = [tuple(l.split("\t")) for l in PINS.read_text().splitlines() if l and not l.startswith("#")]
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "inplace.txt"
        env = dict(os.environ, GENG_INPLACE_REPORT=str(report), CORE_BENCH_OUTPUT=str(Path(tmp) / "core-bench"))
        built = subprocess.run([str(ROOT / "harness" / "bench" / "build.sh")], cwd=ROOT, env=env, capture_output=True, text=True)
        if built.returncode != 0 or not report.exists():
            print((built.stdout + built.stderr).strip()[-2000:])
            print("the core's bench did not build: no report")
            return 1
        facts = {}
        for line in report.read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 4 and parts[2] == "-" and parts[3].startswith("facts:"):
                facts[(parts[0], parts[1])] = parts[3]
    bad = []
    for pin in pins:
        fact = facts.get(pin)
        if fact is None:
            bad.append(f"{pin[0]}.{pin[1]}: not in the report (renamed, or inlined away? update {PINS.name})")
        elif "fresh True" not in fact:
            bad.append(f"{pin[0]}.{pin[1]}: {fact}")
    for b in bad:
        print(b)
    print(f"{len(pins) - len(bad)} of {len(pins)} functions on feed's path have a fresh result")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
