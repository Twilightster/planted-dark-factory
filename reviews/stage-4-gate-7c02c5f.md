# Reviewer: stage 4 gate on 7c02c5f: PASS

**Asked:** Lead 4ac3343b (review step 1). Stage 4, folder `stage-4/`, commit 7c02c5f.
**Clone:** fresh, `%TEMP%\rev-c10-gate-s4-7c02c5f`, HEAD 7c02c5f.
- `stage-4/` tracks 81 files, holds no `.git`, and has no untracked or ignored files.
- `stage-1/`, `stage-2/` and `stage-3/` trees are unchanged since their verdicts (`git rev-parse <commit>:stage-N`):

| Folder | Verdict commit | Tree then | Tree at 7c02c5f |
|---|---|---|---|
| stage-1 | 90a0d3c | 39842354… | 39842354… SAME |
| stage-2 | 1e0bd11 | 34c8ea4a… | 34c8ea4a… SAME |
| stage-3 | b6502d8 | 8d3d742f… | 8d3d742f… SAME |

**Raw output:** `reviews/stage-4-raw/gate-7c02c5f/`. **Heavy-run rule:** the harness ran after the heavy count read 0. Before that I waited for the Spec Tester's `drive_s4.py` to end.

## 1. Harness, default mode, one run, new --out
`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-gate-s4-7c02c5f --stage 4 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-gate-7c02c5f` (`harness-console.txt`):
```
  stage 1: pass  (log: ...\rev-s4-gate-7c02c5f\stage-1.log)
  stage 2: pass  (log: ...\rev-s4-gate-7c02c5f\stage-2.log)
  stage 3: pass  (log: ...\rev-s4-gate-7c02c5f\stage-3.log)
  stage 4: pass  (log: ...\rev-s4-gate-7c02c5f\stage-4.log)
highest contiguous stage: 4
claimed stage: 4 on the shipped checks
```
- **`report.json`:** revision 7c02c5fd8a98…, mode host, state completed, highest_contiguous 4, claimed_stage 4.
- **Counts:** 8/8, 12/12, 6/6, 6/6 passed, with 0 leaks and 0 fabrications (`stage-N.counts.json`).

**Harness: PASS.** Each of stages 1–4 passes on its own line.

## 2. Container, network off
- **Build:** run once from the clone's `stage-4/` with `docker build --network none -t rev-c10-s4:7c02c5f .`. Exit 0, image sha256:5d025f8602… (`container-build.txt`).
- **Run:** `docker run -d --network none -e PORT=8080`. It showed NetworkMode=none and Running=true, and `/health` answered 200 `{"status":"ok"}` from inside.
- **Restart with records** (`restart_probe_s4.py`, `container-run.txt`), run inside the container:
  - **Before:** 17 keyed POSTs, one of each record kind stage 4 keeps: releases, scans (including a late scan), advisories, an amendment, a withdrawal, a flag with `since`, an acceptance, a yank, a freeze and a plan. The last is a repeated amendment.
  - Then `docker kill` and `docker start`, after which health was 200 again.
  - **After:** 12 reads are SAME: exposures now, `as_of` 5 and 8, and `as_of=15&known=14`; the summary now and at as_of 12; both advisories; and the deployments now and in the past. All 17 keys replay their first answer. **BAD 0.**

**Container: PASS.**

## 3. Tests against the container
**Method:** with network none no port can be published, so the tests ran inside the container. They used `BASE_URL=http://127.0.0.1:8080`, `SERVICE_SRC=/srv` and `STAGE1/2/3_SRC=/t/stage-N`, with the clone's `tests/` and `stage-1..3/` copied in.

| Suite | Policy | Result | Raw |
|---|---|---|---|
| tests/stage-4 | unset | **Ran 60, OK (skipped=1)**. The skip is S4-35, "run with PLAN_POLICY=baseline". | `container-stage4-tests.txt` |
| tests/stage-4 | PLAN_POLICY=baseline (service and tests) | **Ran 60, OK** | `container-stage4-tests-baseline.txt` |
| tests/stage-3, unchanged | unset | Ran 127, failures=25 (15 names) | `container-stage3-*.txt` |
| tests/stage-2, unchanged | unset | Ran 127, failures=23, skipped=4: 16 product failures, plus 7 `test_05_dashboard` that need Playwright, which the image lacks (as at the stage-2/3 gates) | `container-stage2-*.txt` |
| tests/stage-1, unchanged | unset | Ran 177, failures=49 | `container-stage1-*.txt` |

- The earlier-stage failure counts (25, 16 and 49) match the Builder's report.
- Per the Lead, judging the S4-43 earlier-stage tests is with the Spec Tester. I record the counts here and do not judge them.

**tests/stage-4: PASS under both policies.**

## Verdict of this gate: PASS on 7c02c5f
- The harness passes stages 1, 2, 3 and 4, and claims stage 4.
- The container builds and runs offline, and its records survive a kill and start.
- tests/stage-4 passes, 60 tests under each policy.
- The earlier stage trees are unchanged.
- The clone and the image `rev-c10-s4:7c02c5f` are kept for the later steps. No container is left running.
