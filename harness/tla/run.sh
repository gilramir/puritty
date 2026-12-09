#!/usr/bin/env bash
# Model-check the specs here (docs/tla.md) in each scenario, as built and with
# their Fixed changes (TL4, TL9), and hold each answer to expect.tsv. TLC comes from the
# nixpkgs devbox.json pins its other tools from.
# Then (TL13) the walks of the real RestoreMachine are held to Restore.tla by
# traces.py: a walk the spec cannot follow is the spec and the code apart.
# Usage: harness/tla/run.sh [scenario ...] [traces]   (all, and traces, by default)
# A run's whole output, its trace with it, is in $TMPDIR/puritty-tla/.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tla=$(nix --extra-experimental-features 'nix-command flakes' build --no-link --print-out-paths \
    github:NixOS/nixpkgs/c80073788adf88abfdc443465311f00e7a231600#tlaplus)
work=${TMPDIR:-/tmp}/puritty-tla
mkdir -p "$work"
traces=
if [ $# -eq 0 ]; then
    set -- $(cd "$here" && ls MC_*.cfg | sed "s/^MC_//; s/\.cfg$//")
    traces=1
fi
for a in "$@"; do
    [ "$a" = traces ] && traces=1
done
set -- $(for a in "$@"; do [ "$a" = traces ] || echo "$a"; done)
status=0
for s in "$@"; do
    for v in built fixed; do
        # TLC reads a config only beside its spec: each run in a directory
        # of its own, the modules copied in
        dir=$work/$s.$v
        rm -rf "$dir" && mkdir -p "$dir"
        cp $(ls "$here"/*.tla | grep -v /MC_) "$here/MC_$s.tla" "$dir/"
        if [ $v = fixed ]; then
            sed 's/^    Fixed = FALSE$/    Fixed = TRUE/' "$here/MC_$s.cfg" >"$dir/MC_$s.cfg"
        else
            cp "$here/MC_$s.cfg" "$dir/MC_$s.cfg"
        fi
        out=$work/$s.$v.out
        # -deadlock: a settled state with nothing left to do is the end, not
        # a fault; -difftrace: a trace's steps show only what changed
        (cd "$dir" && "$tla/bin/tlc" -deadlock -difftrace -workers auto -metadir "$dir/states" \
            -config "MC_$s.cfg" "MC_$s.tla") >"$out" 2>&1 || true
        if grep -q "^Model checking completed. No error has been found" "$out"; then
            got=ok
        else
            got=$(sed -n 's/^Error: \(Invariant\|Temporal properties\|Action property\) \([A-Za-z]*\).*/\2/p; s/^Error: Temporal properties were violated.*/temporal/p' "$out" | head -1)
            got=${got:-error}
        fi
        want=$(awk -F'\t' -v s="$s" -v v="$v" '$1==s && $2==v {print $3}' "$here/expect.tsv")
        states=$(sed -n 's/^\([0-9,]*\) distinct states found.*/\1/p; s/.*generated, \([0-9,]*\) distinct states found.*/\1/p' "$out" | tail -1)
        if [ "$got" = "$want" ]; then
            printf '%-10s %-6s %-16s %s states\n' "$s" "$v" "$got" "$states"
        else
            printf '%-10s %-6s %-16s expected %s  (%s)\n' "$s" "$v" "$got" "${want:-nothing}" "$out"
            status=1
        fi
    done
done
if [ -n "$traces" ]; then
    python3 "$here/traces.py" "$tla" "$work" || status=1
fi
exit $status
