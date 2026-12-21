#!/bin/sh
# run_pb.sh <PB> harness|team : "harness" plants the bug (clone must be clean) and runs the shipped harness --stage 4;
# "team" checks the plant is in place, runs tests/stage-4 under the default policy and PLAN_POLICY=baseline, restores.
PB=$1; PART=$2; R=/c/Users/HP/Desktop/df26/c10/result-c10/reviews/stage-4-raw/pb-7c02c5f
C="$(cygpath -u "$TEMP")/rev-c10-pb-s4-7c02c5f"; K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
PY=$K/.venv/Scripts/python.exe; OUT=/c/Users/HP/Desktop/df26/c10/checks-c10/rev-s4-pb-7c02c5f-$PB
cd "$C" || exit 2
if [ "$PART" = harness ]; then
  if [ -z "$PLANTED" ]; then [ "$(git status --short stage-4 | wc -l)" = 0 ] || { echo "clone not clean"; exit 4; }
  $PY $R/plant.py $PB stage-4/app || exit 3; fi
  git diff -- stage-4 > $R/$PB.patch
  echo "== $PB harness $(date +%T)"
  (cd $K && timeout 280 $PY -m harness run --track exposure --repo "$(cygpath -w "$C")" --stage 4 --out "$(cygpath -w "$OUT")") > $R/$PB-harness.txt 2>&1
  echo "harness exit=$?"; grep -E "^  stage|claimed|highest" $R/$PB-harness.txt
  cp "$OUT/stage-4.log" $R/$PB-harness-stage-4.log
  grep -E "^FAILED|^ERROR|[0-9]+ (passed|failed)" $R/$PB-harness-stage-4.log
else
  git diff -- stage-4 | diff -q - $R/$PB.patch >/dev/null && echo "plant in place: $PB.patch" || { echo "plant missing"; exit 5; }
  for POL in default baseline; do
    echo "== $PB team $POL $(date +%T)"
    if [ $POL = baseline ]; then E="PLAN_POLICY=baseline"; else E="-u PLAN_POLICY"; fi
    env $E STAGE1_SRC="$C/stage-1" STAGE2_SRC="$C/stage-2" STAGE3_SRC="$C/stage-3" timeout 140 $PY tests/stage-4/local.py --src stage-4 --out "$(cygpath -w "$TEMP")/rev-s4-pb-$PB-$POL.txt" > $R/$PB-team-$POL.txt 2>&1
    echo "team exit=$?"; tail -n 3 $R/$PB-team-$POL.txt
    cp "$TEMP/rev-s4-pb-$PB-$POL.txt" $R/$PB-team-$POL-full.txt 2>/dev/null
    grep -E "^(FAIL|ERROR):" $R/$PB-team-$POL-full.txt 2>/dev/null
  done
  [ -n "$KEEP" ] || git checkout -- stage-4; echo "dirty after restore: $(git status --short stage-4 | wc -l)"
fi
