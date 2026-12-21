# Reviewer step 3: PB7-alt and PB7 planted again on the improved version e5cd156 (default `bundle`)

**Asked:** Lead 4b8aabdd.
- Plant PB7-alt (S3-19) and PB7 (S3-23) from e4152b1, each alone, on a frozen clone of e5cd156 with tests/stage-3 at 848e929, under the default policy.
- For each bug, name the tests that catch it and say whether the harness catches it.
- Check that PB1, PB3, PB4, PB5, PB6 and PB8 sit in code the improvement left alone.

## Setup
**Clone:** `%TEMP%\rev-c10-pb-s3-e5cd156`, a fresh clone at e5cd156 with tests/stage-3 checked out from 848e929.
- At e5cd156, tests/stage-3 is the same as at 848e929 (the diff is empty), which is 127 tests.
- The clone was clean before each plant. The repo was not touched.

**Machine:** only one run of tests/stage-3 at a time, as the Lead asked. The Spec Tester's `--jobs 6` recheck ran on the machine at the same time.

**Plants:** `reviews/stage-3-raw/pb-bundle/plant.py` from e4152b1, unchanged. Every anchor matched exactly once in e5cd156.
- **PB7-alt:** in `policy_bundle.plan`, the `bundle` plan's own board stops seeing requirements on a package (`build.board.required_by = lambda package: ()`). This happens only in the new path.
- **PB7:** three edits:
  - `rule3.py`: `if left < 0:` → `if False:`, so the set search ignores the free slots;
  - the add loop of `policy_bundle.fill` adds only the upgrades of a set that fit;
  - `policy_start.add_set` gets the same filter.
  - Together they leave part of a set in the plan.

**Runner:** `reviews/stage-3-raw/pb-e5cd156/run_part.sh <PB> harness|team`, the same runner as `pb-234c93a` pointed at this clone.
1. **harness:** checks the clone is clean, plants the bug, then runs `harness run --track exposure --repo <clone> --stage 3` in host mode.
2. **team:** checks the plant is in place (the diff equals `<PB>.patch`), then runs `tests/stage-3/local.py --src stage-3` with `STAGE1_SRC` and `STAGE2_SRC` set to the clone's folders. It restores with `git checkout -- stage-3`, and "dirty after restore: 0" was printed both times.

**Control on the same code, unbugged:** the gate on e5cd156 (`stage-3-gate-e5cd156.md`, 70965f8) gave harness stages 1, 2 and 3 pass.

**Raw output:** `reviews/stage-3-raw/pb-e5cd156/`.
- `<PB>.patch`, `<PB>-harness.txt`, `<PB>-harness-stage-{1,2,3}.log`, `<PB>-team-default.txt` and `<PB>-team-default-full.txt`;
- `runs.txt`, which is the console;
- `diff-check.txt`.

## Results

| # | Row | Harness s1 / s2 / s3 | tests/stage-3, default (127) |
|---|---|---|---|
| PB7-alt | S3-19 "so does every requirement on an upgraded package" | pass / pass / **fail: 2 failed, 4 passed**. Highest contiguous stage is 2: **caught** | **caught**: failures=26, 26 FAIL lines |
| PB7 | S3-23 "With two slots no set fits" + "carried out at the same time" | pass / pass / pass (6 passed): **not caught** | **caught**: failures=18, 18 FAIL lines |

### Tests that caught PB7-alt

**Harness (2 tests):**
- `test_sample.py::test_an_upgrade_keeps_what_requires_it_working` (assert False)
- `test_sample.py::test_a_small_quarter_with_requirements_adds_up` ("day 3: d3: wren/api 1.0.0 requires wren/libz …")

**tests/stage-3 (26 tests):**
- test_03_plans:
  - `AfterASet`: test_four_slots_add_the_single_upgrade_after_the_set, test_three_slots_hold_the_set_and_no_more, test_two_slots_hold_neither
  - `Example`: test_one_slot_and_no_slot, test_three_slots_close_the_exposure_with_the_three_upgrades, test_three_slots_in_plain, test_two_deployments_share_the_three_slots, test_two_slots_then_three_on_the_next_day
  - `RuleThree`: test_an_upgrade_of_a_client_makes_way_for_the_next, test_the_boundaries_of_the_requirement_on_the_upgraded_package
  - `Sets`: test_a_set_shares_a_slot_with_an_upgrade_on_another_deployment, test_one_slot_is_not_enough_for_the_set, test_three_slots_in_plain, test_two_slots_in_plain
- test_05_restart_import_parallel:
  - `Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
  - `Transfer`: test_an_export_holds_what_came_after_an_import, test_an_import_restores_the_past_and_the_requirements
- test_06_ways:
  - `Bridge`: test_after_the_bridge_one_slot_closes_it, test_three_slots_close_the_exposure, test_two_slots_move_only_what_rule_3_allows_alone
  - `Bundle`: test_a_set_is_not_copied_to_a_deployment_it_breaks, test_no_part_of_a_set_beside_a_single_upgrade
  - `Fit`: test_the_newest_release_is_not_always_allowed, test_two_upgrades_each_allowed_alone_but_not_together
  - `Guard.test_every_set_that_can_be_added_is_in_the_plan`
  - `Whole.test_one_slot_takes_the_single_upgrade`

### Tests that caught PB7 (tests/stage-3, 18 tests)
- test_03_plans:
  - `AfterASet.test_two_slots_hold_neither`
  - `Example`: test_one_slot_and_no_slot, test_two_slots_in_plain, test_two_slots_leave_the_exposure_open, test_two_slots_then_three_on_the_next_day
  - `PerDeployment`: test_a_deployment_without_clients_shares_the_slot, test_two_slots_reach_only_the_deployment_without_clients
  - `RuleThree`: test_a_requirement_of_the_upgraded_package_must_hold, test_an_upgrade_of_a_client_makes_way_for_the_next
  - `Sets`: test_one_slot_is_not_enough_for_the_set, test_two_slots_in_plain
- test_05_restart_import_parallel:
  - `Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
  - `Transfer`: test_an_export_holds_what_came_after_an_import, test_an_import_restores_the_past_and_the_requirements
- test_06_ways:
  - `Bridge.test_two_slots_move_only_what_rule_3_allows_alone`
  - `Bundle`: test_a_set_is_not_copied_to_a_deployment_it_breaks, test_no_part_of_a_set_beside_a_single_upgrade
  - `Whole.test_one_slot_takes_the_single_upgrade`

## PB1, PB3, PB4, PB5, PB6, PB8: the code they patch is unchanged
The output is in `diff-check.txt`, run in the clone.
- `git diff --stat 234c93a e5cd156 -- stage-3/app` lists only six changed files: `load.py`, `planner.py`, `policy_bundle.py`, `policy_common.py`, `rule3.py` and `service.py`.
- The bugs patch four other files: `requires.py` (PB1, PB3), `past.py` (PB4, PB5), `state.py` (PB6) and `upgrade.py` (PB8). For each, `git diff 234c93a e5cd156 -- <file> | wc -l` is 0.

So none of the six needs planting again, and their results on 234c93a stand (`stage-3-pb-1.md`, `stage-3-pb-2.md`).

## Counts on the final planner

| Bugs | Caught by the harness that came with the job (stage 3) | Caught by the team's tests (tests/stage-3) |
|---|---|---|
| PB7-alt, PB7 on e5cd156 | 1 of 2 (PB7-alt) | 2 of 2 |
| All 8 (PB1, PB3, PB4, PB5, PB6, PB8 from 234c93a, where their code is the same) | 3 of 8 (PB7-alt, PB4, PB5) | 8 of 8 |

Every bug was caught by at least one test that was run, so nothing goes to the Spec Tester.
