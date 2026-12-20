#!/bin/bash
# usage: runbug.sh PBn ; plants, runs harness + team tests + driver, restores
B=$1; G=/c/Users/HP/AppData/Local/Temp/rev-c10-s1-gate-c22343c; W=/c/Users/HP/AppData/Local/Temp/rev-c10-work; O=$W/pb/$B; mkdir -p $O
cd $G && git checkout -q -- stage-1 && python $W/plant2.py $B && git diff -- stage-1 > $O/diff.txt
cd /c/Users/HP/Desktop/df26/starfield-buildathon-2026 && timeout 240 .venv/Scripts/python.exe -m harness run --track exposure --repo $G --stage 1 --out /c/Users/HP/Desktop/df26/c10/checks-c10/rev-pb-$B-$RANDOM > $O/harness.txt 2>&1
LOGDIR=$(grep -o "log: [^)]*stage-1.log" $O/harness.txt | head -1 | sed 's/log: //'); [ -n "$LOGDIR" ] && cp "$LOGDIR" $O/harness-stage-1.log
cd /c/Users/HP/Desktop/df26/c10/result-c10 && timeout 270 python tests/stage-1/local.py --src $G/stage-1 --limit 250 --out $O/team-full.txt > $O/team.txt 2>&1
cd /c/Users/HP/Desktop/df26/c10/result-c10 && timeout 90 python tools/drive_s1.py --src $G/stage-1 --seed 7301 --sequences 15 --limit 75 > $O/driver.txt 2>&1; echo "driver exit $?" >> $O/driver.txt
cd $G && git checkout -q -- stage-1 && git status --short stage-1 | wc -l > $O/restored.txt
echo "== $B"; grep "stage 1:" $O/harness.txt; grep -E "^(FAILED|ERROR) |failed|passed" $O/harness-stage-1.log | tail -8; tail -3 $O/team.txt; grep -E "^(FAIL|ERROR):" $O/team-full.txt | head -12; grep -E "sequences from seed|driver exit" $O/driver.txt; echo "restored-dirty-files: $(cat $O/restored.txt)"
