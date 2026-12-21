#!/bin/sh
# run_one.sh <PB|none>: plant in the clone, run the shipped harness (--stage 3) and tests/stage-3 (default policy), restore.
PB=$1; R=/c/Users/HP/Desktop/df26/c10/result-c10/reviews/stage-3-raw/pb-234c93a
C="$(cygpath -u "$TEMP")/rev-c10-pb-s3-234c93a"; K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
PY=$K/.venv/Scripts/python.exe; OUT=/c/Users/HP/Desktop/df26/c10/checks-c10/rev-s3-pb-234c93a-$PB
cd "$C" || exit 2
[ "$PB" = none ] || $PY $R/plant.py $PB stage-3/app || exit 3
git diff -- stage-3 > $R/$PB.patch
echo "== $PB harness $(date +%T)"
(cd $K && timeout 280 $PY -m harness run --track exposure --repo "$(cygpath -w "$C")" --stage 3 --out "$(cygpath -w "$OUT")") > $R/$PB-harness.txt 2>&1
echo "harness exit=$?"; grep -E "^  stage|claimed|highest" $R/$PB-harness.txt
for s in 1 2 3; do cp "$OUT/stage-$s.log" $R/$PB-harness-stage-$s.log 2>/dev/null; done
echo "== $PB team default $(date +%T)"
STAGE1_SRC="$C/stage-1" STAGE2_SRC="$C/stage-2" timeout 200 $PY tests/stage-3/local.py --src stage-3 > $R/$PB-team-default.txt 2>&1
echo "team exit=$?"; tail -n 3 $R/$PB-team-default.txt; F=$(grep -o "full output: .*" $R/$PB-team-default.txt | sed "s/full output: //"); [ -n "$F" ] && cp "$(cygpath -u "$F")" $R/$PB-team-default-full.txt; grep -E "^(FAIL|ERROR):" $R/$PB-team-default-full.txt 2>/dev/null
git checkout -- stage-3; echo "dirty after restore: $(git status --short stage-3 | wc -l)"
