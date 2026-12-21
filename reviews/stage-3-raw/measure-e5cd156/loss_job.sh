#!/bin/sh
# Usage: sh loss_job.sh <policy: default|baseline> <profile> <seeds> <port> <name>
# Plays world_3 quarters (default size) with tools/loss.py against stage-3 of the frozen clone at e5cd156,
# started from source (fresh DATA_DIR, own port); loss.py stops the service by its PID. Output: <name>.txt/.json here.
P=$1; PR=$2; SEEDS=$3; PORT=$4; N=$5
T=$(cygpath -u "$TEMP"); C=$T/rev-c10-measure-s3-e5cd156; R=/c/Users/HP/Desktop/df26/c10/result-c10
O=$R/reviews/stage-3-raw/measure-e5cd156; K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
if [ "$P" = default ]; then unset PLAN_POLICY; else export PLAN_POLICY=$P; fi
cd "$R" && timeout 285 $K/.venv/Scripts/python.exe tools/loss.py --world 3 --profile $PR --port $PORT --seeds $SEEDS \
  --start "python -m app" --cwd "$(cygpath -w "$C/stage-3")" --json "$(cygpath -w "$O/$N.json")" > "$O/$N.txt" 2>&1
echo "exit $?" >> "$O/$N.txt"
