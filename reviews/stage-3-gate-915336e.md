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

## 4. Container, network off
- **Build:** one build from the clone's `stage-3/` with `docker build --network none -t rev-c10-s3:915336e .`, in 13 s. Image sha256:48e4ecb96e9b… (`container-build.txt`).
- **Start:** `docker run -d --name rev-c10-s3-gate --network none rev-c10-s3:915336e`. `NetworkMode=none`, `Running=true`, and `/health` answered 200 from inside the container (`container-run.txt`).
  - With network none, no port can be published, so every test ran inside the container against its own service.
  - The settings were `BASE_URL=http://127.0.0.1:8080`, `SERVICE_SRC=/srv`, `STAGE1_SRC=/t/stage-1` and `STAGE2_SRC=/t/stage-2`, with the clone's `tests/`, `stage-1/` and `stage-2/` copied in under `/t`.

**Stage 3 tests, inside the container:**
- `python -m unittest discover` in `/t/tests/stage-3`: **Ran 115 tests in 18.203s, OK**.
- Raw: `container-stage3-tests.txt`.

**Earlier stages' tests, unchanged, each from its own folder inside the container:**
- **tests/stage-2:**
  - Result: Ran 127 tests, FAILED (failures=23, skipped=4), which is 20 test names (`container-stage2-failnames.txt`).
  - 13 of the 20 are the same 13 that `earlier_on_s3.py` lists from source in section 3, with the added `via` / `requires` fields.
  - The other 7 are `test_05_dashboard`. Each says "the dashboard tests need Playwright with Chromium", which the image does not hold. This is the same as at the stage-2 gate. They are not a product failure.
- **tests/stage-1:**
  - Result: Ran 177 tests, FAILED (failures=48).
  - These are the same 48 names as from source in section 3 (`diff` empty). All 48 come from the added fields.

**Restart probe** (`restart_probe_s3.py`, raw `container-restart-probe.txt`):
- **Before:** 21 keyed POSTs covering every kind of record stage 3 keeps:
  - wren releases with requires;
  - a release refused for requiring its own package (422);
  - a refused duplicate (409 already_released);
  - heron and plain releases, one with `requires: []`;
  - advisories in wren and heron;
  - scans on days 2, 3 and 4, so the past has history;
  - exploited;
  - a change;
  - a token;
  - a freeze;
  - a yank;
  - a plan.
  Plus 30 reads: 6 of the present and 24 of the past (`as_of` 0..5 on `/exposures`, `/summary`, `/deployments/d1` and `/deployments/d2`).
- Then `docker kill` and `docker start`. Health was 200 again.
- **After the restart:**
  - All 21 keys repeat their first answer byte for byte, including both refusals.
  - All 30 reads are equal.
  - `as_of=6` (above the highest day) is still 422.
  - The old token gives 401 and the new one 200.
  - A stale day gets stale_time.
  - The day-6 plan upgrades api to 2.0.0 on d1 only together with libz 2.0.0, which is api's requirement, and leaves the frozen d2 alone.
  - **BAD 0.**
- **The floor:**
  - A stage-2 service was started inside the container from `/t/stage-2`, on its own port with its own data. It took requests up to day 9, was exported and then stopped by its handle.
  - The import into the stage-3 service gave 204. `as_of` 0 and 8 then gave 422 on all three reads, and 9 gave 200.
  - After `docker kill` and `docker start`, the answers are the same. **BAD 0.**
- The container was removed afterwards. The image is kept for later steps.

**Still to come** in this file:
- 50 in flight on the largest standard quarter against the 0.8 s line.
