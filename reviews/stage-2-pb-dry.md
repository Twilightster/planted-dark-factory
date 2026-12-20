# Stage 2 planted bugs, dry run, group 1, on 78f6e2a

This is a dry run, not the counted planted-bug step, which comes later on the stage's final commit. Each bug is one small patch against 78f6e2a's `stage-2/`, stored in `stage-2-pb/<id>.patch` and written by `stage-2-pb/make_patches.py`.
- The patches were applied one at a time in a scratch clone outside the repo, `%TEMP%\rev-c10-s2-pbdry-78f6e2a`, and each was undone with `git checkout -- stage-2`. Every restore left 0 dirty files.
- Nothing was committed to `stage-2/`.

**Suite:** the Spec Tester's tests/stage-2 **at fab1bbd**, exported with `git archive fab1bbd tests` to `%TEMP%\rev-c10-tests-fab1bbd`. It was run with `python <that>/tests/stage-2/local.py --src <scratch>/stage-2`.
- Control, without a bug: `Ran 66 tests — OK`.
- Raw output: `stage-2-pb/raw/<id>.txt` and `control.txt`.

| Bug | Rule | Patch | Suite at fab1bbd |
|---|---|---|---|
| S2-08 | The same version, not the same text (already_released, unknown_release) | state.py `released_as` returns the release only when its text equals the request's | **CAUGHT**: FAILED (failures=17) |
| S2-14 | wren rule 3: a numeric identifier is newer than an alphanumeric one | orders.py: a numeric identifier's rank is 1 → -1 (numeric older) | **CAUGHT**: FAILED (failures=28) |
| S2-18 | heron rule 3: ... rc, then no suffix, then `.post` | orders.py `_HERON_RANK`: no suffix 4 ↔ post 5 swapped | **CAUGHT**: FAILED (failures=5) |
| S2-21 | crane: `~` is older than the end of a run | orders.py `_crane_rank("~")` 0 → 2 (between the end and the letters) | **CAUGHT**: FAILED (failures=13) |

The failure counts include subtests.

**Result: 4 of 4 caught** by the team suite at fab1bbd. No missing test went to the Spec Tester.

## Failing tests (all in test_02_versions; ×n = failing subtests)

- **S2-08**:
  - test_a_release_of_the_same_version_is_already_released ×10
  - test_65_characters_that_are_the_same_version_as_a_short_one
  - test_a_range_holds_the_same_version_however_written
  - test_a_release_takes_the_text_of_its_ecosystem
  - test_a_scan_may_write_a_released_version_differently
  - test_a_scan_that_rewrites_the_version_keeps_the_exposure
  - test_an_upgrade_names_the_release_as_it_was_released
  - test_an_upgrade_to_the_same_version_closes_nothing
- **S2-14**:
  - test_rule_3_pre_releases ×25
  - test_rule_3_a_numeric_identifier_is_newer_than_an_alphanumeric_one
  - test_wren
  - test_wren_the_newest_pre_release_is_the_numeric_one
- **S2-18**:
  - test_rules_3_and_4_the_suffix ×2
  - test_heron
  - test_rule_3_each_kind_against_each_other
  - test_rule_4_the_suffix_number_is_a_number
- **S2-21**:
  - test_the_characters_of_a_run_in_the_revision ×5
  - test_the_characters_of_a_run ×4
  - test_crane
  - test_crane_a_tilde_revision_is_older
  - test_the_end_of_a_run
  - test_the_upstream_part_decides_before_the_revision

## Note: a first run on a moving suite, set aside

The first pass ran the tests from the shared working folder. The Spec Tester committed test_03_plans_yanks_freezes (182f4f5) during that pass, so the S2-14, S2-18 and S2-21 runs collected 106 tests, including group 2 tests that 78f6e2a cannot pass, and their counts are void. That raw output is kept in `stage-2-pb/raw/first-run-mixed-suite/`. The table above comes from the frozen fab1bbd suite only.
