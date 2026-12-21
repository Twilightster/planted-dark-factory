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

## 2. Team suite tests/stage-3 (`local.py --src stage-3`), on the clone
`STAGE1_SRC` and `STAGE2_SRC` were set to the clone's `stage-1` and `stage-2`.

| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 115 tests in 37.759s, OK | team-default*.txt |
| PLAN_POLICY=baseline | Ran 115 tests in 38.963s, OK | team-baseline*.txt |

## 3. Earlier stages' tests unchanged, from their own folders (`tools/earlier_on_s3.py`), from source
Each tool run makes two passes over the same, unedited tests: first straight, then through a filter that takes out only the fields the stage-3 text adds.

**tests/stage-2:**
- `straight: ran 127, failed 13; filtered: ran 127, failed 1`. Exit code 0.
- The remaining 1 is `Restart.test_every_stage_2_record_survives_a_hard_kill`. It starts its own service, and the only difference in it is `'via'`.
- 0 fail for another reason.
- The 13 match the count DECISIONS gives for S3-42 (13 tests). Raw: `s2-on-s3.txt`.

**tests/stage-1:**
- `straight: ran 177, failed 48; filtered: ran 177, failed 1`. Exit code 0.
- The remaining 1 is the test that starts its own service.
- 0 fail for another reason.
- The 48 match S3-42 (177 run, 48 fail). Raw: `s1-on-s3.txt`.

Under S3-42 and its DECISIONS lines, these failures come only from `via`, `requires` and `ecosystem`, the fields the later texts add. They are expected, not faults.

**Still to come** in this file:
- the container with network none, with the tests inside it and a restart probe;
- 50 in flight on the largest standard quarter against the 0.8 s line.
