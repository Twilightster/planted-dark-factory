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
