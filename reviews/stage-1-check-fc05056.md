# Stage 1: team check on Builder commit fc05056 (timing repair)

By the Spec Tester, for the Lead. The stage folder was taken from the commit itself, outside
the repo, so nothing uncommitted is in it:

    mkdir ../st-work/src-fc05056
    git archive fc05056 stage-1 | tar -x -C ../st-work/src-fc05056
    python tools/check_s1.py --src ../st-work/src-fc05056/stage-1 --out ../st-work/check-fc05056.txt

Exit 0. The summary as written by the tool (check_s1.py at cd3609c):

```
team check, stage 1: C:\Users\HP\Desktop\df26\c10\st-work\src-fc05056\stage-1 (not in a git repository)
PASS  tests, PLAN_POLICY unset: 177 tests, OK  [78 s]
PASS  tests, PLAN_POLICY =baseline: 177 tests, OK  [75 s]
PASS  driver, policy unset, plans against rules 3 and 4: 8 of 8 sequences from seed 400, 960 steps, 0 with a difference; plans compared with rules 3 and 4 of section 1  [22 s]
PASS  driver, policy baseline, plans against section 14: 8 of 8 sequences from seed 500, 960 steps, 0 with a difference; plans compared with the starting policy of section 14  [22 s]
PASS  plan timing, full volume, 50 in flight: slowest POST /plans over 6 rounds: 0.414 s; slowest of all requests: 0.439 s; limit 1 s  [25 s]
RESULT: PASS in 178 s (limit 300 s); raw output in C:\Users\HP\AppData\Local\Temp\c10-check-76oesjj9
```

Against the run on the working tree before the repair (58cdcf2 plus uncommitted files): the
slowest POST /plans went from 0.641 s to 0.414 s, the slowest of all requests from 0.735 s
to 0.439 s; tests and driver are unchanged, 177 of 177 both ways and no difference.
