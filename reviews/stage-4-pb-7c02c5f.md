# Reviewer: stage 4 planted bugs 1–4 on 7c02c5f (RULES PB rows S4-10, S4-18, S4-19, S4-21)

**Asked:** Lead ca27d3ea, review step 3, bugs 1–4.
**Scratch clone:** fresh, outside the repo: `%TEMP%\rev-c10-pb-s4-7c02c5f`, HEAD 7c02c5f.

**Method:**
- Each bug is planted alone by `plant.py`. The exact diff is saved as `PB-xx.patch`.
- The shipped harness runs first: `--stage 4`, run from source, with a new `--out` under checks-c10.
- Then tests/stage-4 runs through `tests/stage-4/local.py`, run from source, twice: with PLAN_POLICY unset and with PLAN_POLICY=baseline.
- Before the team run, the script confirms the plant is still in place.
- Then `git checkout -- stage-4` restores the clone, and the script checks that it is clean again (0 changed files after each bug).

**Raw output:** `reviews/stage-4-raw/pb-7c02c5f/`: `plant.py`, `run_pb.sh`, `PB-xx.patch`, `PB-xx-harness*.txt|log` and `PB-xx-team-{default,baseline}[-full].txt`. Every count below comes from those runs.

| PB | Row | Bug planted (one rule broken) | Harness (stage 4) | tests/stage-4, default policy | tests/stage-4, PLAN_POLICY=baseline |
|---|---|---|---|---|---|
| PB-10 | S4-10 "Amending … a withdrawn advisory is `409 withdrawn`" (and the record stays as the withdrawal left it) | `handlers/amend.py`: the amendment's severity is written to the advisory before the withdrawn check, so a refused amendment still stores it | **missed**: 6 passed, stage 4 pass | **caught**: failures=9. These are `test_s4_10_a_withdrawn_advisory_takes_no_amendment_withdrawal_or_flag` (6 subtests plus the test), `test_s4_42_an_amendment_and_19_withdrawals_at_once` and `test_s4_41_an_export_holds_what_came_after_an_import` | **caught**: the same 9 |
| PB-18 | S4-18 "Its `opened_day` is the day of its first moment" / "closes and later holds again is a new exposure" | `late.py` `_walk`: an exposure that a late scan parts and that holds again later reuses the old `opened_day` | **missed**: 6 passed, stage 4 pass | **caught**: failures=1, `test_s4_18_opened_day_is_the_day_of_the_first_moment` | **caught**: the same 1 |
| PB-19 | S4-19 "`fix_by` is its `opened_day` plus the days §9 gives for the advisory's `severity` on the day read" | `exposures.py` `after_amendment`: the fix_by of open exposures is no longer moved to the amended severity, so it stays as set at opening | **caught**: 1 failed. `test_a_small_quarter_with_revisions_adds_up`, "day 9: exposures differ" | **caught**: failures=3. These are `test_s4_19_fix_by_follows_the_severity_on_the_day_read`, `test_s4_37_the_quarter_continues_with_the_stage_4_requests` and `test_s4_39_a_stage_2_export_is_still_accepted` | **caught**: the same 3 |
| PB-21 | S4-21 "A scan's `day` may be up to 14 lower than the highest accepted `day`. Any lower is `409 stale_time`" | `late.py`: `DAYS = 14` changed to `15`, so a scan 15 days lower is stored | **caught**: 1 failed. `test_a_late_scan_rewrites_the_days_it_covers`, "expected 409 stale_time, got 200" | **caught**: failures=7. These are `test_s4_21_a_scan_may_be_up_to_14_days_late_and_nothing_else`, `test_s4_24_…`, `test_s4_38_the_floors_after_the_import`, `test_s4_40_…hard_kill` and three `test_s4_41_…` | **caught**: the same 7 |

## Counts
- **Caught by the tests that came with the job (the harness, stage 4):** 2 of 4 (PB-19, PB-21). PB-10 and PB-18 pass the shipped checks.
- **Caught by the team's own tests (tests/stage-4):** 4 of 4, under both policies. Each is caught by the test named for its row.
- **Unobservable bugs:** none. Every bug shows in an API answer.
- **To the Spec Tester:** nothing. No planted bug went uncaught by the team's tests.

## Notes
- **The four spots** are `handlers/amend.py` `Amendments.run`, `late.py` (`DAYS` and `_walk`) and `exposures.py` `after_amendment`. None is planner or policy code.
  - The Builder's uncommitted changes at this moment are `stage-4/app/planner.py`, `stage-4/STATE.md` and `NOTES-builder.md`, so they do not touch these spots.
  - When the improvement commit lands I will confirm the four spots are unchanged, as the Lead asked: `git diff 7c02c5f <commit> -- stage-4/app/handlers/amend.py stage-4/app/late.py stage-4/app/exposures.py`.
- **The heavy-run rule.** It allows one heavy run at a time.
  - The PB-10 harness run started while the heavy count read 1. My command did not stop on a non-zero count. The PB-10 result is a plain pass of all 6 checks and is not timing-sensitive.
  - From PB-18 on, each harness run started only after the count read 0.
- **Earlier stages' tests** are left for the verdict, as the role says.

---

# Planted bugs 5–8 on 7c02c5f (RULES PB rows S4-22, S4-26, S4-32, S4-40)

**Asked:** Lead 878aa8b7, review step 3, bugs 5–8.
**Clone, method and raw files:** the same as for bugs 1–4, kept in the same folder. Every harness run started only after the heavy count read 0. The clone read 0 changed files after each restore.
**Raw-file commits:**
- 1b82579 holds PB-22 and PB-26 (the team runs). My progress note gave this commit as "4b8b0f2", which was wrong.
- 3f035ce holds the PB-26 harness run and the PB-32 and PB-40 team runs.
- 470a302 holds the PB-32 and PB-40 harness runs.

| PB | Row | Bug planted (one rule broken) | Harness (stage 4) | tests/stage-4, default policy (60 tests) | tests/stage-4, PLAN_POLICY=baseline |
|---|---|---|---|---|---|
| PB-22 | S4-22: a late scan sets what the deployment runs now only when no later scan exists | `late.py` `scan()`: the late scan's packages always replace what the deployment runs now | **missed**: 6 passed, stage 4 pass | **caught**: failures=10. These are `test_s4_22_a_late_scan_holds_only_until_the_later_scan`, `test_s4_23_…`, `test_s4_16_…`, `test_s4_18_opened_day_…`, `test_s4_18_s4_20_via_follows_…` (test_09), two `test_s4_40_…` and three `test_s4_41_…` | **caught**: the same 10 |
| PB-26 | S4-26: `known` cuts by the order of acceptance, not by `day` | `moments.py` `late_before`: late scans accepted after the cut still count | **caught**: 1 failed, 5 passed. `test_a_small_quarter_with_revisions_adds_up`, "as of day 13 known on day 17: exposures differ (61 listed, 68 open)" | **caught**: failures=9. These are `test_s4_26_known_cuts_by_the_order_of_acceptance`, `test_s4_27_…`, `test_s4_38_the_floor_holds_…`, `test_s4_42_50_reads_of_what_was_known_…`, two `test_s4_40_…` and three `test_s4_41_…` | **caught**: the same 9 |
| PB-32 | S4-32: `accepted_until` covers every day up to and including `until` | `accepted.py` `until()`: `first <= day < last`, so the acceptance's last day is left out | **missed**: 6 passed, stage 4 pass | **caught**: failures=7. These are `test_s4_32_accepted_until_is_the_highest_until_covering_the_day_read`, `test_s4_33_…`, `test_s4_29_until_is_a_day_at_least_day`, `test_s4_20_the_past_as_it_is_known_now`, `test_s4_40_…hard_kill` and two `test_s4_41_…` | **caught**: the same 7 |
| PB-40 | S4-40: every stage-4 record survives a restart | `state.py` `replay()`: acceptances are not replayed from the journal | **missed**: 6 passed, stage 4 pass | **caught**: failures=2. These are `test_s4_40_a_kill_in_the_middle_of_the_timeline` and `test_s4_40_the_stage_4_records_survive_a_hard_kill` | **caught**: the same 2 |

## Counts, bugs 5–8
- **Caught by the harness (the tests that came with the job):** 1 of 4, PB-26.
- **Caught by the team's tests:** 4 of 4, under both policies. Each is caught by the test named for its row.
- **Unobservable bugs:** none.
- **To the Spec Tester:** nothing.

## Counts, all eight bugs in stage 4
- **Harness:** 3 of 8 (PB-19, PB-21, PB-26).
- **Team's tests:** 8 of 8.

## Recheck of the Spec Tester's test_10 (6077772, P-f and P-g)
I ran the repo's `tests/stage-4/test_10_acceptance_edges.py` against the clone's stage-4, under both policies (`test10.sh`, raw output in `T10-*.txt`):
- **Clean 7c02c5f:** ran 2 tests, OK, under both policies.
- **PB-32 planted:** failures=1 under both policies. The failure is `test_s4_32_s4_33_an_acceptance_of_the_opening_day_alone`, so the P-g test catches the off-by-one on the last day.
- **P-f** (`test_s4_42_s4_30_…`) passes on both.

## Unchanged at the final commit
These files hold planted-bug spots from steps 1–8. When the improvement commit lands I will check them with:

`git diff 7c02c5f <commit> -- stage-4/app/handlers/amend.py stage-4/app/late.py stage-4/app/exposures.py stage-4/app/moments.py stage-4/app/accepted.py stage-4/app/state.py`
