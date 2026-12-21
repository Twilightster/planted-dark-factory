# Reviewer: recheck of the Builder's faster set search at 30af77d — PASS (one answer-time warning)

**Setup**
- Frozen clone at 30af77d: `%TEMP%\rev-c10-recheck-s3-30af77d`. The service ran from `stage-3/` source on my own ports, 18490–18498, with a fresh data folder each time. Each service was stopped by its own handle. I checked that no listener was left on the timing ports after a run that hit the time limit.
- Raw output is in `reviews/stage-3-raw/recheck-30af77d/`. Slice 1 was committed as 7aea2eb.

## 1. Plans equal to 0ef0039, and lawful (world_3 seed 1, default size, default policy)
`audit-g2/plans_w3.py` played the quarter. After each 201 `POST /plans` it judged the plan with `tools/plan_check_s3.py` against `GET /_test/export`. The plans were compared one by one with the 0ef0039 run in `audit-g2/plans-w3-*.jsonl` (`plans-compare.txt`).

| Profile | Plans | Identical to 0ef0039 | Lawful | Upgrades |
|---|---|---|---|---|
| standard | 90 | **90** | **90** | 4,851 |
| shared | 90 | **90** | **90** | 4,747 |
| staggered | 90 | **90** | **90** | 4,468 |

- In total, 270 of 270 plans are identical to 0ef0039's and lawful.
- Each run stopped afterwards at the audit's first `as_of` read, the same as at 0ef0039. That is group 3, which is not in yet.

## 2. Plan answer time, 50 in flight, world_3 largest quarter (300 deployments, 180 days), seed 1
- **Method** (`rev_time_w3.py`): service A plays the largest quarter of the profile, unchanged. Every 10th day (shared) or 12th day (standard, staggered), just before the simulator's own plan, A's state is copied to service B through export and import, outside any timing.
- **Bursts:** B takes two bursts of 50 requests sent at once through a barrier, each burst on a fresh copy of the state:
  - 6 × `POST /plans`, with slots 1000 in the first burst and the simulator's own slots (6 or 18) in the second;
  - 22 × `GET /summary`;
  - 22 × `GET /exposures?limit=500`.
- Each answer is timed on its own connection. Every burst gave one 201 and five 409 already_planned, and every GET gave 200.
- Each run had a 270 s deadline, so the play reached day 156–170 of 180. The burst days cover 0..156 or 0..170.

| Profile | Burst days | Slowest plan, slots 1000 | Slowest plan, simulator slots | Slowest of all 50 | Simulator's own slowest on A |
|---|---|---|---|---|---|
| standard | 14 (0..156) | **0.813 s** (day 108) | 0.379 s | **0.858 s** (day 156, slots 1000 burst) | 0.455 s |
| shared | 18 (0..170) | 0.588 s (day 130) | 0.461 s | 0.614 s | (cut at day 170 by the time limit) |
| staggered | 14 (0..156) | 0.649 s (day 132) | 0.324 s | 0.656 s | 0.189 s |

- **The Lead's condition (8a8cd80), under 1 s: met.** The slowest answer measured is 0.858 s, so the 2.95 s plan of 0ef0039 is gone.
- **Warning:** the standard largest quarter goes past four fifths of the limit (0.8 s), with plans of 0.806 s (day 156) and 0.813 s (day 108) at slots 1000. Under the operator rule, an answer over 0.8 s with the job's tool sends a build back at the verdict. I am sending it to the Builder now as an early notice; it is not a failure of the Lead's condition.
- The "no response within 1 s" and "connection closed" lines at the end of the staggered and standard runs came from my own 270 s deadline stopping the services (wall time 269 s). They are not answers from the build.
- Raw: `time-<profile>.txt` and `.jsonl`, `time-summary.txt`.

## 3. PB anchors at 30af77d
- PB1 and PB3 apply unchanged.
- PB7-alt and PB7 no longer applied: rule3.py was rewritten (`broken` became `faults`, `room` became the free count in `step`). `plant.py` now has `@30af77d` entries:
  - PB7-alt drops `for other in above:`;
  - PB7 replaces `if left < 0:` with `if False:` and adds only the set upgrades that fit.
- All four apply (`anchors-30af77d.txt`, `*@30af77d.patch`).
- Dry run against tests/stage-3 at 3df2458 (test_01..03, 79 tests), on 30af77d (`pb/runs.txt`). The unplanted clone gives 79 OK under each policy.

| Plant | default | baseline |
|---|---|---|
| PB1@30af77d | caught, 1 | caught, 1 |
| PB3@30af77d | caught, 4 | caught, 4 |
| PB7-alt@30af77d | caught, 24 | caught, 24 |
| PB7@30af77d | caught, 10 | caught, 9 |

## 4. The Spec Tester's new tests (3df2458) against the bug they were written for
- **The bug:** the starting policy stops after adding a set, with no walk again. In plant.py it is `STOP@30af77d`.
- **Default policy:** caught, 2 failures, both in AfterASet: `test_four_slots_add_the_single_upgrade_after_the_set` and `test_a_thousand_slots_add_it_too`.
- **Baseline:** caught, 3 failures: the same two plus `Example.test_two_deployments_share_the_three_slots`.
- This closes the missing test from my group 2 audit.

## Result
**PASS on 30af77d:**
- 270 of 270 plans are identical to 0ef0039's and lawful.
- The slowest answer at 50 in flight on the largest quarters is 0.858 s, under 1 s.
- All 4 PB anchors apply, and each plant is caught.
- The new AfterASet tests catch the stop-after-set bug.

One warning goes to the Builder: standard largest, slots 1000, answers at 0.81–0.86 s, above the 0.8 s line used at the verdict.

## 2b. Timing to day 180, standard largest quarter only (Lead's request after c9873f1)
**Method**
- The full play with bursts does not reach day 180 within 5 minutes, so I split it into steps of 5 minutes or less.
- **Saving the states** (`rev_save_w3.py`): service A played world_3 seed 1, standard, largest, unchanged. From the given day on, just before each of the simulator's `POST /plans`, A's state and the simulator's own plan body went to `day-<d>.json`, outside any timing.
  - Run 1 started at day 150 and reached day 173 at its deadline.
  - Run 2 replayed from day 0 and saved days 174–179. It then ran to the end, where the audit's first `as_of` read stopped it (group 3, expected).
  - The 30 state files are kept outside the repo, in `%TEMP%\rev-c10-w3-states-standard`.
- **Timing the bursts** (`rev_burst_files.py`): for each day, service B (own port, fresh data) imported the state, then took the same two bursts of 50 at once as in section 2:
  - 6 × `POST /plans` with slots 1000, or with the simulator's own slots (6 or 18);
  - 22 × `GET /summary`;
  - 22 × `GET /exposures?limit=500`.
  - Each burst ran on a fresh import.
  - Chunks: days 156–167 and 168–179, plus a repeat of days 175–179.
  - Nothing else of mine was running. CPU load was 45% after the repeat, from other seats on the machine.
- Every burst gave one 201 and five 409 already_planned, and every GET gave 200.

| Run | Days | Slowest plan, slots 1000 | Slowest plan, simulator slots | Slowest of all 50 | Days with an answer over 0.8 s |
|---|---|---|---|---|---|
| chunks 1+2 | 156–179 (24 days, 48 bursts) | **1.273 s** (day 179); the 201 alone took 1.162 s | 0.588 s (day 165, slots 18) | **1.273 s** (day 179) | **175 (1.103 s), 177 (0.939 s), 179 (1.273 s)**, all in the slots-1000 burst |
| repeat | 175–179 (5 days, 10 bursts) | 0.545 s (day 179) | 0.344 s | 0.578 s | none |

- The 201 plan at slots 1000 took 1.019 s on day 175, 0.860 s on day 177 and 1.162 s on day 179. On the other 21 days it took 0.256–0.547 s.
- At the simulator's own slots, the slowest plan on any day from 156 to 179 is 0.588 s.
- The simulator's own slowest answer on A was 0.238 s in save run 1, days 0–173. Run 2's summary line was cut before that field.

**Reading**
- The slowest answer on days 156–179 is **1.273 s**: `POST /plans {"day":179,"slots":1000}`, 50 in flight, on the day-179 state of world_3 seed 1, standard largest.
- This is above the Lead's 1 s condition (8a8cd80) and above the 0.8 s line. On the same states, the repeat stayed at 0.545 s or less, so the spikes do not come back every time.
- The operator rule counts the maximum over all runs, so **1.273 s is the figure that counts**. Section 2's "under 1 s" therefore holds only to day 156.
- This is the first answer-time send-back for the set search. It goes to the Builder with the input, the call and the time.
- Raw: `save-standard.txt`, `save-standard-2.txt`, `time-standard-late-1.txt`, `time-standard-late-2.txt`, `time-standard-late.jsonl`, `time-standard-late-repeat.*`, `time-standard-late-summary.txt`.
