# Reviewer gate: stage 2 on commit 6fdcaa3 (stage-2/ as at 31085ad)

**Commit and clone:**
- Commit 6fdcaa3 exists. `stage-2/` tree is 7c1893c with 51 tracked files and no `.git` inside.
- `git diff 31085ad 6fdcaa3 -- stage-1 stage-2 tests` is empty.
- Everything below ran on a fresh clone at 6fdcaa3: `%TEMP%\rev-c10-gate-s2-6fdcaa3`.
- Raw output: `reviews/stage-2-raw/gate-31085ad/`.

## 1. The job's checking tool (harness), default mode
Command, run from the kickoff folder:

`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-gate-s2-6fdcaa3 --stage 2 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad`

- I pointed `--repo` at the fresh clone of 6fdcaa3, not the shared folder. Its `stage-2/` tree is the same, 7c1893c.
- Exit code 0, 98 s.

The lines, word for word (from `harness-console.txt`):

```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-2.log)
  stage 3: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-3.log)
highest contiguous stage: 2
claimed stage: 2 on the shipped checks
```

**Results by stage** (from `report.json`, revision 6fdcaa301dae73d9e49bc66413864c4aa06582ac, mode host):
- Stage 1: 8 of 8 passed (`stage-1.log`: "8 passed in 29.11s").
- Stage 2: 12 of 12 passed (`stage-2.log`: "12 passed in 48.78s"). The upgrade source was this clone's stage-1.
- Stage 3: the probe fails, as it should, since there is no stage 3: 0 of 6 passed, stopped after 1 failure.

Stage 1 and stage 2 each read pass, and the claimed stage is 2.

## 2. Team suite tests/stage-2 (local.py --src stage-2), on the clone
| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 125 tests in 65.255s, OK (skipped=4). The 4 skipped are baseline-only tests | team-default.txt |
| PLAN_POLICY=baseline | Ran 125 tests in 77.673s, OK | team-baseline.txt |

## 3. tools/s1_on_later.py (tests/stage-1 unchanged against stage-2)
`straight: ran 177, failed 48; filtered: ran 177, failed 1`. Exit code 0.

- 47 of the 48 fail only because answers now carry the added `ecosystem` field. The filter removes that field, and these pass.
- The remaining 1 is test_07_restart_transfer.test_every_record_survives_a_hard_kill. It starts its own service, so the filter cannot stand in front of it. Its assertion shows the only difference is `'ecosystem': 'plain'` in `packages`.
- 0 fail for another reason.
- Raw: `s1-on-later.txt`.

## 4. Container, network off
- **Build:** one build from the clone's `stage-2/` with `docker build --network none -t rev-c10-s2:6fdcaa3 .`, in 11 s. Image sha256:4acfae5a26ad…
- **Start:** `docker run -d --name rev-c10-s2-gate --network none rev-c10-s2:6fdcaa3`. `NetworkMode=none`, and `/health` answered 200 from inside the container. With network none no port can be published, so every test ran inside the container.
- **Test copies:** the clone's `tests/` and `stage-1/` were copied in as `/t/tests` and `/t/stage-1`. The tests ran unchanged against the container's own service, with `BASE_URL=http://127.0.0.1:8080`, `SERVICE_SRC=/srv` and `STAGE1_SRC=/t/stage-1`.

**Stage 2 tests 01–04 inside the container:**
- Result: Ran 118 tests in 20.661s, OK (skipped=4, the baseline-only tests).
- Raw: `container-stage2-tests.txt`.
- test_05 (the dashboard) needs Playwright and Chromium, which the image does not hold, so it did not run in there. It passed 7 of 7 from source in both team runs above.

**Stage 1 tests, unchanged, from their own folder inside the container:**
- Result: Ran 177 tests in 55.165s, FAILED (failures=48).
- Raw: `container-stage1-tests.txt`.
- These are the same 48 names that s1_on_later's straight run lists (`diff` empty). Its filtered run shows 47 of them differ only by the added `ecosystem` field. The remaining 1 is the own-service restart test, whose only difference is also `'ecosystem': 'plain'`.

**Restart probe** (`restart_probe_s2.py`, raw `container-restart-probe.txt`):
- **Before:** 20 keyed POSTs covering every kind of record stage 2 keeps:
  - releases in heron, wren, crane and plain;
  - a refused duplicate, 409 already_released;
  - advisories in heron and plain;
  - two scans;
  - exploited;
  - a change;
  - a token;
  - a freeze;
  - a yank, and a refused yank, 409 already_yanked;
  - a plan.
  Plus 6 reads.
- Then `docker kill` and `docker start`. Health was 200 again.
- **After the restart:**
  - All 20 keys repeat their first answer byte for byte, including both refusals.
  - All 6 reads are equal.
  - The old team token gives 401 and the new one 200.
  - The yank is still refused already_yanked.
  - A stale day is refused with stale_time.
  - The day-5 plan leaves out the frozen d1 and has no upgrade to the yanked heron libz 2.0.
  - **BAD 0.**
- The container was stopped and removed afterwards. The image is kept for later steps.

## Verdict for step 1: PASS
- Harness: stage 1 pass, stage 2 pass, claimed stage 2.
- Team suite: 125 OK in both policies.
- Inside the network-off container: stage 2 tests 118 OK. The stage 1 tests show only the 48 expected differences, all from the added ecosystem field.
- The records survive a hard kill.
- Nothing goes to the Builder.
