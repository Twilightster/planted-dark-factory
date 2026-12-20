# Stage 1 planted bugs — commit c22343c — part 1 (PB1–PB4)

The bugs were planted one at a time in the fresh clone `%TEMP%\rev-c10-s1-gate-c22343c`, with the service run from source. After each bug the clone was restored with `git checkout -- stage-1`, and every restore left 0 dirty files. Nothing was committed to stage-1/.

For each bug three test sets were run:
- **Harness:** the shipped tests through the harness, default mode: `harness run --track exposure --stage 1` on the clone.
- **Team:** `python tests/stage-1/local.py`, which runs the team tests in tests/stage-1 (174 tests at c22343c).
- **Driver:** `python tools/drive_s1.py --seed 7301 --sequences 15 --limit 75`.

Raw output for every bug is in `stage-1-raw/pb/PBn/`: diff.txt, harness.txt, harness-stage-1.log, team.txt, team-failures.txt and driver.txt. The scripts are `stage-1-raw/pb/plant.py` and `runbug.sh`.

## Results

| PB | Rule (§) | Harness | Team | Driver |
|---|---|---|---|---|
| PB1 | S1-48 fix_by band for severity 90 (§9) | CAUGHT (1 of 8 failed) | CAUGHT (9 failed) | CAUGHT (5 differences in 7 sequences) |
| PB2 | S1-15 versions compared by number (§3) | **MISSED** (8 passed) | CAUGHT (8 failed) | CAUGHT (7 differences in 9 sequences) |
| PB3 | S1-02 `fixed` is outside the range (§3) | CAUGHT (2 of 8 failed) | CAUGHT (18 failed) | CAUGHT (6 differences in 11 sequences) |
| PB4 | S1-13 refusals do not raise the highest day (§3) | **MISSED** (8 passed) | CAUGHT (12 failed) | CAUGHT (4 differences in 4 sequences) |

Caught, counted two ways:
- By the tests that came with the job: **2 of 4** (PB1, PB3).
- By the team's own tests: **4 of 4** in the team tests, and **4 of 4** in the driver.

No bug went uncaught, so no missing test was sent to the Spec Tester for PB1–PB4.

## Diffs and failing tests

**PB1**, in exposures.py, inside `if severity >= 90:`:
```
-        return opened_day + 7
+        return opened_day + 30  # PB1
```
- Harness: test_sample::test_a_small_quarter_adds_up. world_1 reports "day 3: exposures differ".
- Team:
  - test_04: test_fix_by_bands, test_fix_by_bands_when_the_publication_opens, test_overdue_is_later_than_fix_by
  - test_05: test_weight_steps
  - test_07: test_every_record_survives_a_hard_kill, test_a_document_the_service_did_not_produce, test_an_export_changes_nothing, test_an_import_restores_the_exporting_service
  - test_08: test_2_the_full_volume_is_all_there

**PB2**, in versions.py key():
```
-    a, b, c = text.split(".")
-    return (int(a), int(b), int(c))
+    return text  # PB2: compare as text
```
- Harness: no test failed.
- Team:
  - test_02: test_ranges_that_are_not_ranges (3 subtests), test_ranges_that_are_ranges (3 subtests: 1.9.0/1.10.0, 9.0.0/10.0.0, 1.2.9/1.2.10)
  - test_04: test_versions_compare_as_numbers
  - test_08: test_3_fifty_in_flight_each_within_1_s

**PB3**, in versions.py, in the range test and in inside():
```
-    if rng["fixed"] is not None and not vkey < key(rng["fixed"]):
+    if rng["fixed"] is not None and not vkey <= key(rng["fixed"]):
-        if (low is None or vkey >= low) and (high is None or vkey < high):
+        if (low is None or vkey >= low) and (high is None or vkey <= high):
```
- Harness: test_a_plan_closes_it_after_the_next_scan and test_a_small_quarter_adds_up. world_1 reports "0 of 1 slots used while …".
- Team:
  - test_04: test_a_publication_opens_one_on_every_deployment_inside, test_closed_and_open_again_is_a_new_exposure, test_null_bounds, test_range_bounds, test_several_ranges, test_versions_compare_as_numbers
  - test_05: test_a_change_moves_the_windows_of_later_plans, test_a_plan_changes_nothing_a_deployment_runs, test_an_upgrade_closes_when_no_range_holds_the_version, test_only_inside_a_window, test_slots_are_used_while_an_upgrade_closes_something, test_two_packages_on_one_deployment, test_versions_are_compared_as_numbers
  - test_06: test_a_repeated_plan_is_the_first_plan
  - test_07: test_every_record_survives_a_hard_kill, test_a_document_the_service_did_not_produce, test_an_export_changes_nothing, test_an_import_restores_the_exporting_service

**PB4**, in service.py _write, inside `except ApiError as e:`:
```
+            if e.status in (409, 422) and resp['error']['code'] != 'stale_time':
+                state.day = max(state.day, clean['day'])  # PB4
```
- Harness: no test failed.
- Team:
  - test_01: test_refusals_do_not_raise_the_highest_day, test_a_token_in_use_is_taken
  - test_02: test_a_second_flag_is_already_exploited, test_the_same_package_and_version_twice_is_already_released
  - test_03: test_what_was_not_released_is_unknown_release
  - test_04: test_overdue_is_later_than_fix_by
  - test_05: test_the_day_is_the_highest_accepted
  - test_08: tests 1–5

## New Spec Tester tests from a672b07, run against c22343c

These tests cover the audit gaps A27 and A25. They were run from source with the repo's tests/stage-1/local.py and `--src <clone>/stage-1`:
- `test_09*.py`, with test_stalled_bodies_do_not_delay_other_requests: `Ran 1 test in 7.022s — OK`.
- `test_07*.py`, which includes the new test_its_own_export_with_one_part_altered: `Ran 8 tests in 14.603s — OK`.

Raw output is in `stage-1-raw/new-tests-a672b07/`.

PB5–PB8 follow in part 2.
