#!/bin/sh
# Usage: sh run_one.sh <bug id, e.g. S2-08> <harness|default|baseline>
# Applies <bug>.patch to the frozen clone of 4462423, runs one set of tests on the bugged copy,
# restores stage-2/ with git checkout and prints the number of dirty files (must be 0).
BUG=$1; PART=$2
T=$(cygpath -u "$TEMP"); C=$T/rev-c10-pb-s2-4462423; O=$(cd "$(dirname "$0")" && pwd)
K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
git -C "$C" apply "$O/$BUG.patch" || { echo "apply failed"; exit 2; }
echo "applied $BUG: $(git -C "$C" status --short | tr '\n' ' ')"
case $PART in
  harness)
    (cd "$K" && timeout 280 .venv/Scripts/python.exe -m harness run --track exposure --repo "$(cygpath -w "$C")" \
        --stage 2 --out "$(cygpath -w "$T/rev-pb-harness-$BUG")") > "$O/raw/$BUG-harness.txt" 2>&1
    echo "harness exit $?"; grep -E "stage [0-9]:|claimed|highest" "$O/raw/$BUG-harness.txt"
    for n in 1 2; do cp "$T/rev-pb-harness-$BUG/stage-$n.log" "$O/raw/$BUG-harness-stage-$n.log" 2>/dev/null; done ;;
  default|baseline)
    if [ "$PART" = baseline ]; then export PLAN_POLICY=baseline; else unset PLAN_POLICY; fi
    export STAGE1_SRC="$(cygpath -w "$C/stage-1")"
    (cd "$C" && timeout 280 python tests/stage-2/local.py --src "$(cygpath -w "$C/stage-2")" \
        --out "$(cygpath -w "$O/raw/$BUG-team-$PART-full.txt")") > "$O/raw/$BUG-team-$PART.txt" 2>&1
    echo "team $PART exit $?"; tail -3 "$O/raw/$BUG-team-$PART-full.txt"
    grep -E "^(FAIL|ERROR):" "$O/raw/$BUG-team-$PART-full.txt" | sed 's/ (.*//' | sort | uniq -c ;;
esac
git -C "$C" checkout -- stage-2
echo "dirty after restore: $(git -C "$C" status --short | wc -l)"
