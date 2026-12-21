# Reviewer gate: stage 3 on commit 915336e (work in progress, slice by slice)

**Commit and clone:**
- Commit 915336e exists.
- `stage-3/` has tree 6b497ea, with 64 tracked files and no `.git` inside.
- The planner files (`rule3.py`, `policy_start.py`, `planner.py`) are unchanged since 30af77d: `git diff --stat 30af77d 915336e` on them is empty. `stage-1/` and `stage-2/` are unchanged too.
- Everything below runs on a fresh clone at 915336e, `%TEMP%\rev-c10-gate-s3-915336e`.
- Raw output: `reviews/stage-3-raw/gate-915336e/`.

## 1. The job's checking tool (harness), default mode
Command, run from the kickoff folder:

`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-gate-s3-915336e --stage 3 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-915336e`

- Exit code 0, 115 s.

The lines, word for word (from `harness-console.txt`):

```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-915336e\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-915336e\stage-2.log)
  stage 3: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-915336e\stage-3.log)
  stage 4: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-915336e\stage-4.log)
highest contiguous stage: 3
claimed stage: 3 on the shipped checks
```

**Results by stage** (from `report.json`: revision 915336edf47fad118240bc36bf9f1144982c5f67, mode host, claimed_stage 3):
- Stage 1: "8 passed in 25.80s".
- Stage 2: "12 passed in 40.07s". The upgrade source was this clone's stage-1.
- Stage 3: "6 passed in 15.27s". The upgrade source was this clone's stage-2.
- Stage 4: "1 failed in 3.52s". This is the probe, which fails as expected since there is no stage 4.

Every stage up to and including 3 reads pass on its own line, and the claimed stage is 3. The harness says its run holds only a part of the tests applied before judging.

**Still to come** in this file:
- tests/stage-3 under both policies, and tests/stage-1 and tests/stage-2 unchanged;
- the container with network none, with the tests inside it and a restart probe;
- 50 in flight on the largest standard quarter against the 0.8 s line.
