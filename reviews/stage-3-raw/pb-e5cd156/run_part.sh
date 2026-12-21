#!/bin/sh
# run_part.sh <PB> harness|team : "harness" plants the bug and runs the shipped harness (--stage 3);
# "team" checks the plant is still in place, runs tests/stage-3 (default policy) and restores the clone.
PB=$1; PART=$2; R=/c/Users/HP/Desktop/df26/c10/result-c10/reviews/stage-3-raw/pb-e5cd156
C="$(cygpath -u "$TEMP")/rev-c10-pb-s3-e5cd156"; K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
PY=$K/.venv/Scripts/python.exe; OUT=/c/Users/HP/Desktop/df26/c10/checks-c10/rev-s3-pb-e5cd156-$PB
cd "$C" || exit 2
if [ "$PART" = harness ]; then
  [ "$(git status --short stage-3 | wc -l)" = 0 ] || { echo "clone not clean"; exit 4; }
  $PY $R/../pb-bundle/plant.py $PB stage-3/app || exit 3
  git diff -- stage-3 > $R/$PB.patch
  echo "== $PB harness $(date +%T)"
  (cd $K && timeout 280 $PY -m harness run --track exposure --repo "$(cygpath -w "$C")" --stage 3 --out "$(cygpath -w "$OUT")") > $R/$PB-harness.txt 2>&1
  echo "harness exit=$?"; grep -E "^  stage|claimed|highest" $R/$PB-harness.txt
  for s in 1 2 3; do cp "$OUT/stage-$s.log" $R/$PB-harness-stage-$s.log; done
  grep -E "^FAILED|^ERROR|[0-9]+ (passed|failed)" $R/$PB-harness-stage-3.log
else
  git diff -- stage-3 | diff -q - $R/$PB.patch >/dev/null && echo "plant in place: $PB.patch" || { echo "plant missing"; exit 5; }
  echo "== $PB team default $(date +%T)"
  STAGE1_SRC="$C/stage-1" STAGE2_SRC="$C/stage-2" timeout 230 $PY tests/stage-3/local.py --src stage-3 > $R/$PB-team-default.txt 2>&1
  echo "team exit=$?"; tail -n 3 $R/$PB-team-default.txt
  F=$(grep -o "full output: .*" $R/$PB-team-default.txt | sed "s/full output: //")
  [ -n "$F" ] && cp "$(cygpath -u "$F")" $R/$PB-team-default-full.txt
  grep -E "^(FAIL|ERROR):" $R/$PB-team-default-full.txt 2>/dev/null
  git checkout -- stage-3; echo "dirty after restore: $(git status --short stage-3 | wc -l)"
fi
