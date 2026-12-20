# Reviewer step 3: planted bugs 1–4, stage 2, on a frozen clone of 4462423

**Clone:** `%TEMP%\rev-c10-pb-s2-4462423`, HEAD 4462423.

**Tree note:** the clone's `stage-2/` tree is 19d5828, not the gated 7c1893c. `git diff --stat 31085ad 4462423 -- stage-2` shows three changes, all from the Builder's improvement work:
- a new opt-in `policy_group.py`;
- its line in `planner.py` (`DEFAULT = "ahead"` is unchanged);
- `policy_trace.py`, which runs only with PLAN_TRACE.

The files these bugs touch (`orders.py`, `state.py`) are byte-identical to the gated tree. So is the behaviour under both policies tested here: default (`ahead`) and `baseline`.

**Method:**
- `make_patches.py`, the dry-run maker, wrote one patch per bug against this clone into `stage-2-pb/final-4462423/`. Every anchor matched once.
- `final-4462423/run_one.sh <bug> <part>` handles one bug and one set of tests: it applies the patch with `git apply`, runs the tests, restores with `git checkout -- stage-2`, and prints the number of dirty files. It was 0 after every run.
- The sets of tests:
  - **shipped:** `harness run --track exposure --repo <clone> --stage 2`, host mode. The harness reads the working tree. Its stage 1 and stage 2 lines are recorded.
  - **team:** `tests/stage-2/local.py --src <clone>/stage-2`, under PLAN_POLICY unset and under PLAN_POLICY=baseline.
- Raw output is in `final-4462423/raw/`:
  - `<bug>-harness.txt`
  - `<bug>-harness-stage-1.log` and `<bug>-harness-stage-2.log`
  - `<bug>-team-<policy>-full.txt`
- Controls: the unbugged code gave harness stage 1 and stage 2 pass in the gate (1171fe9), and the team suite gave 127 OK in both policies in the audit (dab14ad). The files the bugs touch and the plan code for both policies are unchanged since then.

| # | Row | Planted bug | Shipped harness (stage 1 / stage 2) | Team, default | Team, baseline |
|---|---|---|---|---|---|
| 1 | S2-08 same version, not same text | `state.py` `released_as` returns the release only when its text equals the request's | pass / **FAIL** (2 of 12): `test_one_version_written_two_ways`, `test_a_small_quarter_in_four_ecosystems_adds_up` | **FAILED** (failures=28), 19 tests, e.g. `test_a_release_of_the_same_version_is_already_released` ×10, `test_two_writings_of_one_version_at_once` | **FAILED** (failures=28), the same tests |
| 2 | S2-14 wren: numeric newer than alphanumeric | `orders.py`: a numeric identifier's rank 1 → -1 (numeric older) | pass / pass (8/8, 12/12): **not caught** | **FAILED** (failures=28): `test_rule_3_pre_releases` ×25, `test_rule_3_a_numeric_identifier_is_newer_than_an_alphanumeric_one`, `test_wren`, `test_wren_the_newest_pre_release_is_the_numeric_one` | **FAILED** (failures=28), the same tests |
| 3 | S2-18 heron: `.dev < a < b < rc < (none) < .post` | `orders.py` `_HERON_RANK`: no suffix 4 ↔ post 5 swapped (`.post` older than no suffix) | pass / pass (8/8, 12/12): **not caught** | **FAILED** (failures=6): `test_rules_3_and_4_the_suffix` ×2, `test_rule_3_each_kind_against_each_other`, `test_rule_4_the_suffix_number_is_a_number`, `test_heron`, `test_a_plan_before_the_yank_may_upgrade_to_it` | **FAILED** (failures=6), the same tests |
| 4 | S2-21 crane: `~` older than the end of a run | `orders.py` `_crane_rank("~")` 0 → 2 (between the end of a run and the letters) | pass / **FAIL** (1 of 12): `test_versions_compare_in_their_ecosystem[crane-1.0~rc1-1-1.0-1]` | **FAILED** (failures=13): `test_the_characters_of_a_run_in_the_revision` ×5, `test_the_characters_of_a_run` ×4, `test_the_end_of_a_run`, `test_crane`, `test_crane_a_tilde_revision_is_older`, `test_the_upstream_part_decides_before_the_revision` | **FAILED** (failures=13), the same tests |

Failure counts include subtests.

## Result, bugs 1–4

| Caught by | Count | Bugs |
|---|---|---|
| The tests that came with the job (shipped harness) | **2 of 4** | S2-08, S2-21 |
| The team's own tests (tests/stage-2), under both policies | **4 of 4** | all four |

- The shipped harness missed S2-14 and S2-18. Each of those still fails 28 and 6 team tests respectively.
- Every bug was caught by a test that was run, so no bug needs the "can it be seen through the API" check. Nothing goes to the Spec Tester.
- Stage 1 passed on the shipped harness for all four bugs. That is expected: stage 1 knows only plain, and none of these patches changes the plain order.
- The earlier-stage team tests (tests/stage-1) are left for the verdict, as RULES.md says.
- Bugs 5–8 (S2-22, 27, 32, 33) follow.

# Planted bugs 5–8, same frozen clone (4462423)

**Method:** the same as bugs 1–4. The patches come from `final-4462423/make_patches_5_8.py`, and `run_one.sh` runs each bug.

Every bug sits in code that **both** policies run, so one plant covers the default and the baseline path:
- `Slots.take`: used by `planner.baseline` and by `policy_common.choose`, which `ahead` uses.
- `State._index_yank` / `live_rel`: read by `planner` candidates and `policy_common.cover`.
- `State.frozen_on`: used by `planner.baseline` and `policy_common.pairs`.
- `transfer._plain`: the stage-1 import, which has no policy.

| # | Row | Planted bug | Shipped harness (stage 1 / stage 2) | Team, default | Team, baseline |
|---|---|---|---|---|---|
| 5 | S2-22 one slot per wren/heron/crane version; plain one each | `slots.py` `Slots.take`: every upgrade takes a slot of its own, as in plain | pass / **FAIL** (1 of 12): `test_upgrades_to_one_version_share_a_slot` | **FAILED** (failures=4): `test_upgrades_of_one_package_to_one_version_share_a_slot` ×3, `test_rule_3_counts_slots` | **FAILED** (failures=7): the same tests, plus `test_baseline_shares_the_slot_and_passes_over_what_does_not_fit`, `test_baseline_the_example_of_the_text`, `test_the_oldest_version_that_closes_and_fits` |
| 6 | S2-27 from the yank on, no plan upgrades to the yanked release | `state.py` `_index_yank`: the yanked release is no longer removed from `live_rel`, so plans may still target it | pass (8/8) / pass (12/12): **not caught** | **FAILED** (failures=4): `test_50_yanks_freezes_releases_and_reads_at_once`, `test_a_plan_before_the_yank_may_upgrade_to_it`, `test_any_policy_leaves_the_yanked_and_the_frozen_out`, `test_no_plan_upgrades_to_a_yanked_release` | **FAILED** (failures=10): `test_a_plan_before_the_yank_may_upgrade_to_it`, `test_any_policy_leaves_the_yanked_and_the_frozen_out`, `test_no_plan_upgrades_to_a_yanked_release`, `test_no_yanked_release_and_no_frozen_deployment`, `test_yanks_and_freezes_answered_before_a_kill_in_the_middle`, `test_every_stage_2_record_survives_a_hard_kill`, and 4 import/export tests (`test_a_stage_1_export_is_accepted`, `test_a_stage_1_export_twice_and_on`, `test_an_export_holds_what_came_after_an_import`, `test_an_import_restores_a_stage_2_service`) |

- Row 6: baseline picks the oldest release that closes the advisory, so a yanked older release becomes its pick, and the import/export tests that plan after a yank fail too. For example, `test_a_stage_1_export_is_accepted` wants plain libz 9.9.9 and gets the yanked 1.2.0. `ahead` picks the newest release, so fewer of its tests touch the yanked one.

| # | Row | Planted bug | Shipped harness (stage 1 / stage 2) | Team, default | Team, baseline |
|---|---|---|---|---|---|
| 7 | S2-32 on a frozen day, no upgrade of that deployment | `state.py` `frozen_on`: `first <= day <= last` becomes `first <= day < last`, so the `until` day no longer counts as frozen | pass / pass: **not caught** | **FAILED** (failures=11): `test_no_upgrade_on_a_frozen_day` ×2, `test_a_freeze_from_its_own_day`, `test_freezes_that_overlap`, `test_any_policy_leaves_the_yanked_and_the_frozen_out`, `test_50_yanks_freezes_releases_and_reads_at_once`, `test_every_stage_2_record_survives_a_hard_kill`, and 4 import/export tests | **FAILED** (failures=12): the same 11, plus `test_no_yanked_release_and_no_frozen_deployment` |
| 8 | S2-33 a stage-1 export is accepted; every package in it is plain | `transfer.py` `_plain`: imported stage-1 packages are filed as wren, not plain | pass / pass: **not caught** | **FAILED** (failures=2): `test_a_stage_1_export_is_accepted`, `test_a_stage_1_export_twice_and_on` | **FAILED** (failures=2, errors=1): the same two. The error is `test_05_dashboard` `test_open_with_the_ops_token_shows_the_fleet` at 1280: `net::ERR_ADDRESS_IN_USE` on the test's own port. That is a fault of the machine, not of the bug; the patch does not touch the page |

## Result, bugs 5–8
| Caught by | Count | Bugs |
|---|---|---|
| The tests that came with the job (shipped harness) | **1 of 4** | S2-22 |
| The team's own tests (tests/stage-2), under both policies | **4 of 4** | all four |

- The shipped harness missed S2-27, S2-32 and S2-33, and showed stage 1 and stage 2 as passed for each.
- Every bug was caught by a team test that was run. Nothing goes to the Spec Tester.
- After every restore, 0 files were dirty in the clone. Nothing was committed to `stage-2/`.
- Over all 8 bugs: the shipped harness caught **3 of 8** (S2-08, S2-21, S2-22), and the team tests caught **8 of 8** under both policies.
- Raw output for each bug: `final-4462423/raw/<bug>-harness*.{txt,log}` and `<bug>-team-<policy>[-full].txt`.
