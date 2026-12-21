#!/bin/sh
# test10.sh clean|PB-xx : runs the repo's tests/stage-4/test_10*.py (Spec Tester 6077772) against the scratch clone's stage-4, both policies.
WHAT=$1; R=/c/Users/HP/Desktop/df26/c10/result-c10; P=$R/reviews/stage-4-raw/pb-7c02c5f
C="$(cygpath -u "$TEMP")/rev-c10-pb-s4-7c02c5f"; PY=/c/Users/HP/Desktop/df26/starfield-buildathon-2026/.venv/Scripts/python.exe
[ "$(git -C "$C" status --short stage-4 | wc -l)" = 0 ] || { echo "clone not clean"; exit 4; }
[ "$WHAT" = clean ] || $PY $P/plant.py $WHAT "$C/stage-4/app" || exit 3
git -C "$C" diff --stat -- stage-4
for POL in default baseline; do
  if [ $POL = baseline ]; then E="PLAN_POLICY=baseline"; else E="-u PLAN_POLICY"; fi
  echo "== test_10 $WHAT $POL $(date +%T)"
  (cd $R && env $E timeout 140 $PY tests/stage-4/local.py --src "$C/stage-4" --pattern "test_10*.py" --out "$(cygpath -w "$TEMP")/rev-t10-$WHAT-$POL.txt") > $P/T10-$WHAT-$POL.txt 2>&1
  echo "exit=$?"; tail -n 3 $P/T10-$WHAT-$POL.txt
  cp "$TEMP/rev-t10-$WHAT-$POL.txt" $P/T10-$WHAT-$POL-full.txt 2>/dev/null
  grep -E "^(FAIL|ERROR):" $P/T10-$WHAT-$POL-full.txt 2>/dev/null
done
git -C "$C" checkout -- stage-4; echo "dirty after restore: $(git -C "$C" status --short stage-4 | wc -l)"
