#!/usr/bin/env bash
# gate.sh's checks on Java (docs/android.md AN13), side by side: about a
# minute and a half. Each part's output is in .harness-work/ssh-jvm/.
# scripted.py needs Python's `cryptography`, so PYTHON names one that has it.
set -uo pipefail
cd "$(dirname "$0")/.."
R=${GENG_LANG:-/home/gram/prj/geng-lang}
python=${PYTHON:-/usr/bin/python3}; work=$(cd ../../.. && pwd)/.harness-work/ssh-jvm; crypto=../../ssh-crypto/tests
export PATH=$R/.devbox/nix/profile/default/bin:$PATH SSH_TESTS=$PWD/jvm/ssh-tests
mkdir -p "$work"
jvm/build.sh > "$work/build.log" 2>&1 || { tail -20 "$work/build.log"; exit 1; }
pids=() names=()
part() { local name=$1; shift; SSH_WORK=$work/$name "$@" > "$work/$name.log" 2>&1 & pids+=($!); names+=("$name"); }
part vectors java -jar $crypto/jvm/crypto-tests.jar $crypto/vectors.txt
part crypto-fuzz java -jar $crypto/jvm/crypto-tests.jar --fuzz 20000
for s in sshd scripted sftp transfer shell-transfer; do part $s "$python" ./$s.py; done
for f in replays/*.txt; do part "fuzz-$(basename "$f" .txt)" "$SSH_TESTS" fuzz "$f" 5000; done
part known-hosts "$SSH_TESTS" known-hosts known-hosts.txt
part config "$SSH_TESTS" config config-cases.txt
part connection "$SSH_TESTS" connection
failed=0
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then echo "ok   ${names[$i]}"; else echo "FAIL ${names[$i]}: $work/${names[$i]}.log"; failed=1; fi
done
exit $failed
