# Reviewer: dry runs of PB4, PB5, PB6, PB8 (group 3) on af90960, against tests/stage-3 at 3df2458: all 4 caught

**Setup**
- The frozen clone of af90960 is `%TEMP%\rev-c10-g3-s3-af90960`. This is the Builder's group 3 work in progress: slice 2, as_of and the stage-2 import.
- The tests are `tests/` at 3df2458, the whole folder, in `%TEMP%\rev-c10-tests-3df2458`. They ran through `python tests/stage-3/local.py --src stage-3`, which starts the service from source on a free port with fresh data, under the default policy.
- `STAGE1_SRC` and `STAGE2_SRC` were set to the clone's `stage-1` and `stage-2`, which test_05 FromStage1/FromStage2 need. The first clean run without them failed those 4 tests on setup ("no stage-2 source"), not on the product; it is kept as `clean-try1-no-stage-src.txt`.
- **Clean clone: 115 run, OK** (`clean.txt`).
- Each plant was applied by `reviews/stage-3-raw/neutral-g2/pb-dry/plant.py <PB>@af90960 stage-3/app`. The script asserts that each anchor appears exactly once. The diff was saved as `<PB>@af90960.patch`, the tests ran, and then `git checkout -- stage-3/app` restored the file. After every plant, `git status` was empty (`runs.txt`).
- **Nothing was planted in the repo.**

| PB | Rule (RULES.md) | The bug (one rule) | Result | Tests that caught it |
|---|---|---|---|---|
| PB4 | S3-30 "The exposures are those open at the end of that day, with the `version` and `via` they had then." | `past.py` Day.scan: `if day > self.day: break` became `>=`, so a scan whose day equals as_of is left out of the view | **caught**: 8 tests, 9 failure entries | test_04 Deployment.the_deployment_of_each_day, Rows.the_exposures_open_at_the_end_of_that_day, Rows.the_version_and_via_they_had_then; test_05 Parallel.50_reads_of_the_past_and_scans_at_once, Restart (2), Transfer (2) |
| PB5 | S3-32 "`overdue` whether `as_of` is greater than `fix_by`" | `past.py` Day.view: `"overdue": self.day > due` became `self.state.day > due`, so overdue is worked out against the highest accepted day | **caught**: 9 tests, 13 entries | test_04 Rows.overdue_is_judged_on_that_day, Rows.the_exposures_open_at_the_end_of_that_day, OtherParameters (2); test_05 Parallel, Restart (2), Transfer (2) |
| PB6 | S3-37 "State survives a restart", for the past | `state.py` replay: after a journalled scan is replayed, the deployment's scan history collapses to its latest scan, so the past is lost over a restart. Live requests and export/import are untouched | **caught**: 2 tests | test_05 Restart.a_kill_in_the_middle_of_the_timeline, Restart.the_past_and_the_requirements_survive_a_hard_kill |
| PB8 | S3-39 "After such an import, `as_of` must also be at least the highest `day` the document records; earlier is `422 validation_failed`." | `upgrade.py`: `new["floor"] = doc["day"]` became `0`, so the floor after an older service's export is not enforced | **caught**: 2 tests | test_05 FromStage1 and FromStage2 .after_it_as_of_starts_at_the_highest_day_of_the_document |

**Notes**
- PB6 is caught only by the two hard-kill tests, as the bug only touches replay. The S3-37 export/reset/import part does not catch it, and it is not meant to.
- PB8 is caught by one test per older stage, and nothing else covers the floor. If the Builder moves the floor elsewhere, the anchor needs to follow it.
- **Sets not run here:**
  - The job's provided tests: that check runs only at the stage-3 gate. Its source is not read.
  - The Spec Tester's driver.
  - Baseline policy: none of these four rules touches the plan.
  - Planting on the final group 3 commit is step three, after the gate. These anchors are ready for it (`plant.py`, `*@af90960` entries).
- Raw output is in `reviews/stage-3-raw/pb-dry-g3/`: `clean.txt`, `PB4.txt`, `PB5.txt`, `PB6.txt`, `PB8.txt`, `runs.txt` and the patches.
