#!/bin/sh
# measure.sh: world_4 loss of e0effbc (clean git archive) with PLAN_POLICY=baseline and unset (default sharp),
# seeds 7-9, all four profiles, then the largest shared seed 2 quarter (default policy). One run at a time;
# each starts only when the heavy-run count is 0. Output goes to $OUT (outside the repo).
K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026; PY=$K/.venv/Scripts/python.exe
R=/c/Users/HP/Desktop/df26/c10/result-c10; A="$(cygpath -u "$TEMP")/rev-c10-imp-s4-e0effbc"
OUT="$(cygpath -u "$TEMP")/rev-c10-imp-s4-e0effbc-meas"; mkdir -p "$OUT"
HS="$(cygpath -w "$TEMP")\rev-c10-heavy.ps1"; PYW="$(cygpath -w "$PY")"
waitfree() { i=0; while [ $i -lt 240 ]; do H=$(powershell -NoProfile -File "$HS" | tr -d '\r'); [ "$H" = 0 ] && return 0; sleep 5; i=$((i+1)); done; return 1; }
run() { # name policy profile seeds size port limit
  N=$1; POL=$2; PROF=$3; SEEDS=$4; SIZE=$5; PORT=$6; LIM=$7
  if ! waitfree; then echo "$(date +%T) $N SKIPPED: heavy count not 0 for 20 min" >> "$OUT/progress.txt"; return; fi
  echo "$(date +%T) $N start (heavy=0)" >> "$OUT/progress.txt"
  if [ "$POL" = baseline ]; then E="PLAN_POLICY=baseline"; else E="-u PLAN_POLICY"; fi
  (cd "$R" && env $E timeout $LIM "$PY" tools/loss.py --world 4 --profile $PROF --seeds $SEEDS --size $SIZE \
     --start "$PYW -m app" --cwd "$(cygpath -w "$A/stage-4")" --port $PORT --json "$(cygpath -w "$OUT/$N.json")") > "$OUT/$N.txt" 2>&1
  X=$?; echo "$(date +%T) $N exit=$X $(tail -n 1 "$OUT/$N.txt")" >> "$OUT/progress.txt"
  if [ $X = 124 ]; then SP=$(sed -n 's/^started pid \([0-9]*\).*/\1/p' "$OUT/$N.txt"); [ -n "$SP" ] && taskkill //PID $SP //F >> "$OUT/progress.txt" 2>&1; fi
}
echo "$(date +%T) runner pid $$" >> "$OUT/progress.txt"
P=18592
for PROF in standard shared staggered interrupted; do
  run $PROF-baseline baseline $PROF 7-9 default $P 1200; P=$((P+1))
  run $PROF-unset unset $PROF 7-9 default $P 1200; P=$((P+1))
done
run largest-shared-2-unset unset shared 2 largest $P 2400
echo "$(date +%T) runner done" >> "$OUT/progress.txt"
