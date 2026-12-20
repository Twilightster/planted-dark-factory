#!/bin/sh
# Usage: sh loss_job.sh <policy: ride|baseline|ahead> <default|largest> <seeds> <port> <name>
# Plays world_2 quarters with tools/loss.py against stage-2 of the clone at e0fe2b4, started from source
# (fresh DATA_DIR, own port); loss.py stops the service by its PID. Output: <name>.txt and <name>.json here.
P=$1; S=$2; SEEDS=$3; PORT=$4; N=$5
T=$(cygpath -u "$TEMP"); C=$T/rev-c10-measure-s2-e0fe2b4; R=/c/Users/HP/Desktop/df26/c10/result-c10
O=$R/reviews/stage-2-raw/measure-e0fe2b4; K=/c/Users/HP/Desktop/df26/starfield-buildathon-2026
if [ "$P" = ride ]; then unset PLAN_POLICY; else export PLAN_POLICY=$P; fi
cd "$R" && timeout 285 $K/.venv/Scripts/python.exe tools/loss.py --world 2 --port $PORT --seeds $SEEDS --size $S \
  --start "python -m app" --cwd "$(cygpath -w "$C/stage-2")" --json "$(cygpath -w "$O/$N.json")" > "$O/$N.txt" 2>&1
echo "exit $?" >> "$O/$N.txt"
