# Reviewer: stage 3 gate on the improved version e5cd156 (default `bundle`)

**Asked:** Lead 2daf9024. This is review send-back round 1 for the improved version. It covers the harness, the container, and 50 in flight on the largest quarter of each profile, against 0.8 s.
It also answers Builder 2cd8cb7d, the recheck of answer-time send-back 2 (staggered day 169).

**Clone:** `%TEMP%\rev-c10-recheck-s3-e5cd156`, a fresh clone of the root repo at e5cd156.
- `stage-3/` is tracked by the root repo and has no `.git` of its own.
- `stage-3/app/planner.py` has `DEFAULT = "bundle"`.

**Machine:** the machine was mine alone (Lead). My runs went one at a time, with 8 python.exe processes on the machine during the timing and no other heavy run.

**Raw output:** `reviews/stage-3-raw/gate-e5cd156/`.

## 1. Harness: default mode, one run, new --out
`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-recheck-s3-e5cd156 --stage 3 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-e5cd156`

The console output is in `harness-console.txt`:
```
  stage 1: pass  (log: ...\rev-s3-gate-e5cd156\stage-1.log)
  stage 2: pass  (log: ...\rev-s3-gate-e5cd156\stage-2.log)
  stage 3: pass  (log: ...\rev-s3-gate-e5cd156\stage-3.log)
  stage 4: fail  (log: ...\rev-s3-gate-e5cd156\stage-4.log)
highest contiguous stage: 3
claimed stage: 3 on the shipped checks
```
- **`report.json`:** revision e5cd1567c376a3af3c42d69167a69c0feb2aae26, mode host, highest_contiguous 3.
- Stage 4 is not built yet and is not part of this gate.
- Stages 1, 2 and 3 each pass on their own line.

**Harness: PASS.**

## 2. Container
- **Build:** `docker build --network none -t rev-c10-s3:e5cd156 .` from the clone's `stage-3/`, in 7.7 s. Image sha256:3b0e9ce2ab71…, recorded in `container-build.txt`.
- **Run:** `docker run -d --network none -e PORT=8080`.
  - It showed NetworkMode=none and Running=true.
  - `/health` answered 200 `{"status":"ok"}` from inside the container.
  - After `docker kill` and `docker start`, `/health` answered 200 again.
  - The container was then removed. All of this is in `container-run.txt`.

**Container: PASS.**

## 3. Answer time: 50 in flight, slots 1000, largest quarter of each profile
**Tool:** `reviews/stage-3-raw/recheck-30af77d/rev_burst_files.py` with `REV_BURSTS=s1000`, the same burst as in the gates of 234c93a and bc604da.

**How each day was timed:**
1. Service B started from the clone's `stage-3/` on its own port (18550–18559) with fresh data.
2. B imported the day's saved state. The import is outside the timing.
3. Through a barrier, B then received 6 × `POST /plans {"day": d, "slots": 1000}`, 22 × `GET /summary` and 22 × `GET /exposures?limit=500` at once. Each request had a 20 s limit.
4. B was stopped by its own handle.

**States:** world_3 seed 1, largest quarter, days 150–179 of each profile. These are the files saved for the earlier gates:
- standard: `rev-c10-w3-states-standard-bc604da`;
- shared and staggered: `*-234c93a`.

The states are inputs of the same size, but they were not played through by `bundle`.

| Profile (largest) | Days | Slowest answer (all 50) | Day | Slowest plan | All answers 200/201/409 | Line 0.8 s |
|---|---|---|---|---|---|---|
| standard | 150–179 (30) | **0.569 s** | 160 | 0.565 s | yes | under |
| shared | 150–179 (30) | **0.452 s** | 166 | 0.449 s | yes | under |
| staggered | 150–179 (30) | **0.433 s** | 173 | — | yes | under |
| staggered, day 169 | in the 30-day pass | 0.428 s | 169 | 0.428 s | yes | under |
| staggered, day 169 ×6 more | 6 runs | **0.414 s** (run 1); the others 0.301–0.373 s | 169 | 0.414 s | yes | under |

- On 234c93a the same day-169 burst reached 0.899 s (plan 0.833 s), with a rerun at 0.803 s. On e5cd156 the most it reached in 7 runs is 0.428 s.
- The files are `burst-standard.txt`, `burst-shared.txt`, `burst-staggered.txt` and `burst-staggered-day169-x6.txt`, each with its `.jsonl`.

**Answer time: PASS.** The slowest answer of all runs is 0.569 s (standard, day 160), which is 71 % of the 1 s limit and under the 0.8 s line. Answer-time send-back 2 (staggered day 169) is fixed on e5cd156.

## Not covered here
These are left for the later steps:
- tests/stage-3 and the earlier stages' tests against the container;
- the restart with records inside the container;
- the planted bugs PB7-alt and PB7 on e5cd156;
- the measurement of both versions;
- the Spec Tester's recheck.

Per the Lead, this gate is the three items above.

## Verdict of this gate
- Harness: PASS. Stages 1, 2 and 3 pass, and the claimed stage is 3.
- Container: PASS. It builds with network off, `/health` answers 200, and it still answers after a kill and start.
- 50 in flight, largest quarter: PASS. Standard 0.569 s, shared 0.452 s, staggered 0.433 s, and day 169 at most 0.428 s. All are under 0.8 s.
