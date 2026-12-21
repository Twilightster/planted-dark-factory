# Reviewer step 3: planted bugs 5–8 of stage 3 (PB4, PB5, PB6, PB8) on the frozen clone of 234c93a

**What was asked:** Lead message 8fcd6cc8. The bugs are PB4 on S3-30, PB5 on S3-32, PB6 on S3-37 (a hard kill) and PB8 on S3-39, all run under the default policy.

## Setup
**Clone:** the same clone as `stage-3-pb-1.md`: `%TEMP%\rev-c10-pb-s3-234c93a`, HEAD 234c93a, with `tests/stage-3` taken from 848e929 (127 tests). The repo was not touched.

**Machine rule** (DECISIONS 2dfe35c): before starting I checked the process list. There were 8 `python.exe` processes, and none was a harness, checker, driver, loss or load run. My own runs went one at a time.

**Plants:**
- `plant.py` holds PB4, PB5, PB6 and PB8. Each one makes the same change as the group-3 dry run (`pb-dry-g3/<PB>@af90960.patch`, 356a99b); the `+`/`-` lines were compared and are identical.
- Since af90960, `past.py` changed by 9 lines and `state.py` by 1. Each anchor still matched exactly once in 234c93a.

**Runs:** `run_part.sh <PB> harness`, then `run_part.sh <PB> team`, as two separate calls.
1. **harness:**
   - checks the clone is clean;
   - plants the bug;
   - runs `harness run --track exposure --repo <clone> --stage 3`, in host mode on the working tree.
2. **team:**
   - checks the plant is still in place (the diff equals `<PB>.patch`);
   - runs `tests/stage-3/local.py --src stage-3` under the default policy, with `STAGE1_SRC` and `STAGE2_SRC` set to the clone's folders;
   - restores with `git checkout -- stage-3`. "dirty after restore: 0" was printed every time.

**Controls, unbugged, on the same code:**
- Harness: stages 1, 2 and 3 pass (gate, 437a536).
- tests/stage-3: 127 OK under default (audit, 6fdb3a9).

**Raw output:** `reviews/stage-3-raw/pb-234c93a/`.
- Per bug: `<PB>.patch`, `<PB>-harness.txt`, `<PB>-harness-stage-{1,2,3}.log`, `<PB>-team-default.txt` and `<PB>-team-default-full.txt`.
- Also `runs.txt` (console) and `counts-2.txt`.

## Results

| # | Row | Planted bug (file) | Harness s1 / s2 / s3 | Team, default (127) |
|---|---|---|---|---|
| PB4 | S3-30 "open at the end of that day, with the `version` and `via` they had then" | `past.py`: `day > self.day` → `day >= self.day`, so the requests made on day `as_of` itself are left out | 8 passed / 12 passed / **1 failed, 5 passed**: **caught** | **caught**: failures=9 in 8 tests |
| PB5 | S3-32 "`overdue` whether `as_of` is greater than `fix_by`" | `past.py`: overdue judged on the present day (`self.state.day`) instead of `as_of` | 8 / 12 passed / **1 failed, 5 passed**: **caught** | **caught**: failures=13 in 9 tests |
| PB6 | S3-37 state survives a restart (hard kill) | `state.py` log replay: after each replayed scan, the deployment keeps only its latest scan, so its earlier scans are lost after a restart | 8 / 12 / 6 passed: **not caught** | **caught**: failures=2 in 2 tests |
| PB8 | S3-39 "`as_of` must also be at least the highest `day` the document records" | `upgrade.py`: after importing an earlier stage's document, the `as_of` floor is 0 instead of the document's day | 8 / 12 / 6 passed: **not caught** | **caught**: failures=2 in 2 tests |

`failures=` counts subtests. "Tests" counts the distinct test methods named on the FAIL lines.

## Tests that caught each bug

**PB4**
- **Harness:** `test_sample.py::test_a_small_quarter_with_requirements_adds_up` ("as of day 0: deployment d1 is …").
- **Team (8 tests):**
  - test_04_as_of:
    - `Deployment.test_the_deployment_of_each_day` (as_of=1 and 4)
    - `Rows.test_the_exposures_open_at_the_end_of_that_day` (as_of=4)
    - `Rows.test_the_version_and_via_they_had_then`
  - test_05:
    - `Parallel.test_50_reads_of_the_past_and_scans_at_once`
    - `Restart.test_a_kill_in_the_middle_of_the_timeline`
    - `Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
    - `Transfer.test_an_export_holds_what_came_after_an_import`
    - `Transfer.test_an_import_restores_the_past_and_the_requirements`

**PB5**
- **Harness:** `test_sample.py::test_a_small_quarter_with_requirements_adds_up` ("as of day 7: exposures differ …").
- **Team (9 tests):**
  - test_04_as_of:
    - `Rows.test_overdue_is_judged_on_that_day`
    - `Rows.test_the_exposures_open_at_the_end_of_that_day` (as_of=2, 3, 4, 5, 9)
    - `OtherParameters.test_a_team_reads_its_own_past`
    - `OtherParameters.test_deployment_limit_after_and_ecosystem`
  - test_05:
    - `Parallel.test_50_reads_of_the_past_and_scans_at_once`
    - `Restart` ×2
    - `Transfer` ×2 (the same ones as PB4)

**PB6** (team only; both tests kill the service with `process.kill()` and restart it on the same data folder):
- `test_05_restart_import_parallel.Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
- `test_05_restart_import_parallel.Restart.test_a_kill_in_the_middle_of_the_timeline`

**PB8** (team only):
- `test_05_restart_import_parallel.FromStage2.test_after_it_as_of_starts_at_the_highest_day_of_the_document`
- `test_05_restart_import_parallel.FromStage1.test_after_it_as_of_starts_at_the_highest_day_of_the_document`

## Counts

| Bugs | Caught by the harness that came with the job (stage 3) | Caught by the team's tests (tests/stage-3, default) |
|---|---|---|
| 5–8 | 2 of 4 (PB4, PB5) | 4 of 4 |
| All 8 on 234c93a (with `stage-3-pb-1.md`) | 3 of 8 (PB7-alt, PB4, PB5) | 8 of 8 |

- Every bug was caught by at least one test that was run, so nothing goes to the Spec Tester.
- Per the Lead, PB7-alt and PB7 will be planted again on the final improved commit at the verdict, because that commit changes the planner.
