# Reviewer: stage 3 rule audit on 234c93a (code = bc604da): PASS, 42 of 42 rows

**What was asked:** Lead message 2f623f32.
1. Rerun my g1, g2 and g3 audit scripts on 234c93a, since `rule3.py` and `policy_start.py` changed for timing.
2. Run tests/stage-3, now 127 tests with test_06_ways, under both policies.
3. Give one line per RULES row S3-01..42: example agreed, test named, PASS or FAIL.

## Setup
- **Clone:** a fresh clone in `%TEMP%\rev-c10-audit-s3-234c93a`, checked out at 234c93a.
  - Only `tests/stage-3` was taken from 848e929, which adds `test_06_ways.py` (df7a99e) and nothing else. `git diff --stat 234c93a 848e929 -- tests` shows only that file.
  - The Builder's improvement-step work after 234c93a (`policy_bundle.py`, `planner.py`) is **not** in this clone.
- **How the services ran:** from source, on my own ports 18530–18548, each with a fresh data folder, and each stopped by its own handle.
- **Raw output:** `reviews/stage-3-raw/audit-234c93a/`. The table comes from `rows.py` there, written to `rows-table.txt`.

## 1. Test and probe runs on 234c93a

| Run | Result | Same as before? | Raw |
|---|---|---|---|
| tests/stage-3 (`local.py`), default policy | Ran 127 tests in 48.241s, OK | 115 on 915336e, plus 12 in test_06_ways | `tests-s3-default*.txt` |
| tests/stage-3, `PLAN_POLICY=baseline` | Ran 127 tests in 50.435s, OK | same | `tests-s3-baseline*.txt` |
| g1 probe `s3_g1_probe.py` (S3-01..18) | 38 PASS, FAILED 0 | 38 on f3fadbb | `g1-probe.txt` |
| g2 probe `s3_g2_probe.py`, default (C11, C13, C14, C25) | 18 PASS, FAILED 0 | 18 on 0ef0039 | `g2-probe-default.txt` |
| g2 probe, baseline | 18 PASS, FAILED 0 | 18 | `g2-probe-baseline.txt` |
| world_3 default size, seed 1: every plan judged by `tools/plan_check_s3.py` | standard 90/90 lawful, shared 90/90, staggered 90/90; 0 broken | plan records **byte-identical** to the g2 audit on 0ef0039 (md5 8844ba00…, 725ad29e…, fa467711…) | `plans-w3-*.txt/.jsonl` |
| g3 audit `g3_audit.py` parts A–E (S3-28..42, oversized input, 5 probes) | A 68, B 24, C 23, D 3, E 2 = **120 PASS, 0 FAIL** | 120 on 915336e | `g3-part-a.txt` … `g3-part-e.txt` |
| tests/stage-2 unchanged on stage-3 (`tools/earlier_on_s3.py`) | straight: ran 127, failed 13; filtered: ran 127, failed 1. 0 fail for another reason | same as 915336e | `earlier-stage-2-on-s3.txt` |
| tests/stage-1 unchanged on stage-3 | straight: ran 177, failed 48; filtered: ran 177, failed 1 (`test_every_record_survives_a_hard_kill`, added fields only). 0 fail for another reason | same as 915336e | `earlier-stage-1-on-s3.txt` |

Notes on these runs:
- **First try of tests/stage-1:** it hit my own 140 s limit after the straight run (log kept as `…-try1-my-timeout.txt`). The rerun with 290 s finished.
- **Dashboard (part E):** it opened in Chromium at 1280×800 and 390×844, with no sideways scroll; the page is 800 px tall wide and 1098 px narrow. The pictures are `audit-234c93a/shots/dashboard-1280.png` and `dashboard-390.png`.
- **The two checks run every time:** both pass in part B.
  - Oversized input: the declared 50 MB, 3 MB and 600 MB bodies got 422 in under 0.01 s.
  - Restart: after a hard kill on the same data, the 12 keyed record kinds, including the ones kept only to recognise a repeat, and 41 past reads were all the same.

## 2. Per row, S3-01..42
For each row:
- **Example agreed** is the Builder-example column of RULES.md.
- **Tests** counts the tests in tests/stage-3 that name the row in their code, with the first three by name. All of them passed under both policies.
- **Probe checks** counts the lines of my own probe output on 234c93a that name the row. Group 2 checks are mapped as C11 → S3-19/20, C13 → S3-22/23, C14 → S3-24 and C25 → S3-25..27, and the world_3 plan check above also bears on S3-19..24.

| Row | Rule (RULES.md) | Example agreed | Tests naming the row (tests/stage-3) | My probe checks on 234c93a | Result |
|---|---|---|---|---|---|
| S3-01 | Requirements "A release may carry `\"requires\"`: a list of up to 10 requirements, each na… | agrees | 4: Record.test_a_requirement_in_plain, Record.test_several_requirements_are_all_shown, Record.test_the_record_keeps_the_order_the_request_gave … | 1 PASS, 0 FAIL | PASS |
| S3-02 HR PB | Requirements "a list of up to 10 requirements" | agrees | 3: UpToTen.test_eleven_requirements_are_refused_and_nothing_is_released, UpToTen.test_one_requirement_is_accepted, UpToTen.test_ten_requirements_are_accepted | 3 PASS, 0 FAIL | PASS |
| S3-03 | Requirements "A release without `requires` requires nothing." + "The release record always… | agrees | 2: Record.test_a_release_without_requires_shows_an_empty_list, Record.test_an_empty_requires_is_a_release_that_requires_nothing | 2 PASS, 0 FAIL | PASS |
| S3-04 | Requirements shape (§4 "a missing field, a wrong type or a value out of range is 422"; "an… | agrees | 8: Shapes.test_a_bound_that_is_not_a_version, Shapes.test_a_name_of_64_characters_is_a_name, Shapes.test_a_package_that_is_not_a_name … | 2 PASS, 0 FAIL | PASS |
| S3-05 | Requirements "Ranges are as in §3, in the ecosystem's order (\"Versions\")." | agrees | 9: Ranges.test_a_bound_longer_than_64_characters, Ranges.test_a_bound_of_another_ecosystem_is_not_a_version, Ranges.test_both_bounds_null … | 3 PASS, 0 FAIL | PASS |
| S3-06 | Requirements "A requirement names a package other than the release's own" | agrees | 1: OwnAndTwice.test_a_release_cannot_require_its_own_package | 1 PASS, 0 FAIL | PASS |
| S3-07 | Requirements "at most once per release" | agrees | 1: OwnAndTwice.test_a_package_is_required_at_most_once | 2 PASS, 0 FAIL | PASS |
| S3-08 | Requirements "The package it names need not have a release yet." | agrees | 2: NotYetReleased.test_the_required_package_need_not_have_a_release, NotYetReleased.test_two_releases_may_require_each_other | 1 PASS, 0 FAIL | PASS |
| S3-09 | §4 check order and §6, for a release with `requires` | agrees | 6: Order.test_a_key_with_other_requires_is_a_reuse, Order.test_a_refusal_is_repeated_under_its_key, Order.test_a_second_release_does_not_change_the_requirements … | 5 PASS, 0 FAIL | PASS |
| S3-10 | Requirements "A package **requires** another on a deployment when the release of the versi… | agrees | 1: RequiresOnADeployment.test_the_release_of_the_version_the_deployment_runs_decides | 1 PASS, 0 FAIL | PASS |
| S3-11 | Top-level packages "A package a deployment runs is **top-level** when no other package the… | agrees | 2: Via.test_a_top_level_package_is_its_own_via, Via.test_the_exposure_of_the_text | 2 PASS, 0 FAIL | PASS |
| S3-12 HR PB | Top-level packages "can be reached by following requirements between packages the deployme… | agrees | 2: Via.test_a_chain_and_two_paths_name_the_top_once, Via.test_a_long_chain | 1 PASS, 0 FAIL | PASS |
| S3-13 | Top-level packages "between packages the deployment runs" | agrees | 2: RequiresOnADeployment.test_a_requirement_counts_whether_or_not_it_holds, Via.test_only_packages_the_deployment_runs_carry_a_path | 1 PASS, 0 FAIL | PASS |
| S3-14 HR | Top-level packages "the list is empty when no top-level package reaches it" | agrees | 1: Via.test_a_cycle_has_no_top_level_package | 1 PASS, 0 FAIL | PASS |
| S3-15 | Top-level packages "Each is named by its package name, in package order" | agrees | 1: Via.test_via_is_in_package_order | 1 PASS, 0 FAIL | PASS |
| S3-16 | Requirements "another package of the same ecosystem" in `via` | agrees | 1: Via.test_a_requirement_stays_in_its_ecosystem | 1 PASS, 0 FAIL | PASS |
| S3-17 | Top-level packages "Every exposure gains `via`" follows what the deployment runs (§1 rule … | agrees | 2: ViaFollowsTheScans.test_a_later_release_of_a_client_changes_via_from_then_on, ViaFollowsTheScans.test_a_scan_changes_via_and_not_the_exposure | 1 PASS, 0 FAIL | PASS |
| S3-18 | Top-level packages "Every exposure gains `via`" | agrees | 2: EveryExposure.test_every_exposure_carries_via, EveryExposure.test_via_is_there_with_every_query_parameter_and_caller | 1 PASS, 0 FAIL | PASS |
| S3-19 HR PB | Plans rule 3 "After a deployment's upgrades in a plan are carried out together ... so does… | agrees | 8: RuleThree.test_an_upgrade_may_not_break_a_requirement_on_its_package, RuleThree.test_an_upgrade_of_a_client_makes_way_for_the_next, RuleThree.test_an_upgrade_that_keeps_the_requirement_on_it … | 8 PASS, 0 FAIL | PASS |
| S3-20 | Plans rule 3 "every requirement of an upgraded package holds" + rule 4 "no set of upgrades… | agrees | 6: AfterASet.test_a_thousand_slots_add_it_too, AfterASet.test_four_slots_add_the_single_upgrade_after_the_set, RuleThree.test_a_requirement_of_the_upgraded_package_must_hold … | 8 PASS, 0 FAIL | PASS |
| S3-21 | Plans rule 3 third sentence speaks of upgraded packages only | agrees | 1: RuleThree.test_a_requirement_broken_between_other_packages_blocks_nothing | 0 PASS, 0 FAIL | PASS |
| S3-22 HR | Plans, the example: "moving both clients to `2.0.0` and `libz` to `1.1.0` together closes … | agrees | 13: Example.test_a_thousand_slots_give_the_same_three_upgrades, Example.test_four_slots_give_the_same_three_upgrades, Example.test_three_slots_close_the_exposure_with_the_three_upgrades … | 10 PASS, 0 FAIL | PASS |
| S3-23 HR PB | Plans, the example: "With two slots no set fits, and the exposure may stay open." + "A dep… | agrees | 7: AfterASet.test_two_slots_hold_neither, Example.test_one_slot_and_no_slot, Example.test_two_slots_in_plain … | 10 PASS, 0 FAIL | PASS |
| S3-24 | Plans rule 3 is judged per deployment, slots as in stage 2 "Plans" | agrees | 7: Example.test_two_deployments_share_the_three_slots, PerDeployment.test_a_deployment_without_clients_shares_the_slot, PerDeployment.test_two_slots_reach_only_the_deployment_without_clients … | 6 PASS, 0 FAIL | PASS |
| S3-25 | A starting policy "an upgrade is added only when rule 3 allows it ... When a walk adds an … | agrees | 11: AfterASet.test_a_thousand_slots_add_it_too, AfterASet.test_four_slots_add_the_single_upgrade_after_the_set, AfterASet.test_three_slots_hold_the_set_and_no_more … | 12 PASS, 0 FAIL | PASS |
| S3-26 | A starting policy "the version it moves to is the oldest that closes the exposure and that… | agrees | 1: RuleThree.test_the_oldest_version_that_rule_3_allows | 12 PASS, 0 FAIL | PASS |
| S3-27 | A starting policy "add such a set with the fewest upgrades" | agrees | 1: Sets.test_a_set_with_the_fewest_upgrades | 12 PASS, 0 FAIL | PASS |
| S3-28 HR | Reading the past "`as_of` query parameter: a day, an integer from 0 to the highest accepte… | agrees | 4: Bounds.test_a_refused_request_does_not_raise_the_bound, Bounds.test_after_a_reset_only_day_0, Bounds.test_from_0_to_the_highest_accepted_day … | 19 PASS, 0 FAIL | PASS |
| S3-29 | Reading the past "checked after `limit` and `after`" + §4 order | agrees | 4: Order.test_a_bad_as_of_comes_before_an_unknown_deployment_in_the_query, Order.test_limit_and_after_are_checked_too, Order.test_the_id_in_the_path_comes_before_as_of … | 5 PASS, 0 FAIL | PASS |
| S3-30 HR PB | Reading the past "The exposures are those open at the end of that day, with the `version` … | agrees | 3: Rows.test_the_exposures_open_at_the_end_of_that_day, Rows.test_the_version_and_via_they_had_then, Rows.test_without_as_of_the_fleet_as_it_is | 5 PASS, 0 FAIL | PASS |
| S3-31 | Reading the past "`exploited` is whether the advisory's `exploited_day` is at most `as_of`… | agrees | 1: Rows.test_exploited_is_judged_on_that_day | 3 PASS, 0 FAIL | PASS |
| S3-32 HR PB | Reading the past "`overdue` whether `as_of` is greater than `fix_by`" | agrees | 1: Rows.test_overdue_is_judged_on_that_day | 3 PASS, 0 FAIL | PASS |
| S3-33 | Reading the past "The summary's `day` is `as_of`, and its counts and `risk` are worked out… | agrees | 2: Summary.test_the_summary_of_each_day, Summary.test_the_weights_use_the_criticality_of_that_day | 8 PASS, 0 FAIL | PASS |
| S3-34 | Reading the past "after every request whose `day` was at most `as_of`, and nothing later" … | agrees | 2: Rows.test_an_exposure_that_closed_and_a_new_one, Rows.test_two_scans_on_one_day_the_last_one_counts | 5 PASS, 0 FAIL | PASS |
| S3-35 | Reading the past "Every other query parameter of `GET /exposures` applies as without `as_o… | agrees | 3: OtherParameters.test_a_team_reads_its_own_past, OtherParameters.test_deployment_limit_after_and_ecosystem, OtherParameters.test_the_page_is_cut_from_the_exposures_of_that_day | 6 PASS, 0 FAIL | PASS |
| S3-36 | Reading the past "`GET /deployments/{deployment_id}` accepts `as_of` too, with the same ru… | agrees | 5: Deployment.test_a_change_of_one_field_keeps_the_other, Deployment.test_the_deployment_of_each_day, Deployment.test_the_same_bounds … | 12 PASS, 0 FAIL | PASS |
| S3-37 HR PB | §2 "State survives a restart" and §13, for the past and the stage-3 records | agrees | 4: Restart.test_a_kill_in_the_middle_of_the_timeline, Restart.test_the_past_and_the_requirements_survive_a_hard_kill, Transfer.test_an_export_holds_what_came_after_an_import … | 20 PASS, 0 FAIL | PASS |
| S3-38 | Upgrades "`POST /_test/import` also accepts a document exported by the stage-2 service. It… | agrees | 1: FromStage2.test_a_stage_2_export_is_accepted | 10 PASS, 0 FAIL | PASS |
| S3-39 HR PB | Upgrades "After such an import, `as_of` must also be at least the highest `day` the docume… | agrees | 1: FromStage2.test_after_it_as_of_starts_at_the_highest_day_of_the_document | 4 PASS, 0 FAIL | PASS |
| S3-40 | Stage 2 "Upgrades" still holds: a stage-1 export imports | agrees | 2: FromStage1.test_a_stage_1_export_is_accepted, FromStage1.test_after_it_as_of_starts_at_the_highest_day_of_the_document | 6 PASS, 0 FAIL | PASS |
| S3-41 HR | §2 "Concurrent requests: up to 50 in flight", with `as_of` and `requires` | agrees | 4: Parallel.test_20_releases_of_one_version_with_two_lists_at_once, Parallel.test_20_times_one_key_and_one_release_with_requirements, Parallel.test_50_reads_of_the_past_and_scans_at_once … | 3 PASS, 0 FAIL | PASS |
| S3-42 | Stage 3 opening "The stage-1 and stage-2 requirements continue to apply, with the changes … | agrees | none in tests/stage-3; covered by tests/stage-1 and tests/stage-2 unchanged (`earlier_on_s3.py`) | 2 PASS, 0 FAIL (dashboard) + s2 127 run, 13 failed, s1 177 run, 48 failed, all on added fields, 0 for another reason | PASS |

**42 of 42 rows PASS, with 0 failures.**
- Every row's example is agreed.
- 41 rows are named by tests in tests/stage-3 that passed under both policies.
- S3-42 has no stage-3 test by design (make_plan.py `ELSEWHERE`). The earlier stages' suites, run unchanged, cover it, and every failure there is on a field stage 3 adds, each with its line in DECISIONS.md.
- S3-21 has no probe line of mine but is named by passing tests.

## 3. Other notes
- **Source sizes:**
  - `policy_common.py` has 289 lines, close to the 300 mark but under it.
  - `state.py` has 266 lines and `rule3.py` 243.
  - No file is over 300 lines.
- **Answer time:** this is not part of the audit. On this code, the gate (437a536) measured staggered day 169 at 0.899 s. The Lead folded send-back 2 into the improvement step (848e929).
- **Still to come for stage 3:**
  - planted bugs PB1–8 on the final commit (step three);
  - the Spec Tester's driver with my own seeds;
  - the verdict with the full gate.

## Result
**PASS on 234c93a:**
- tests/stage-3 127/127 under both policies;
- probes 38 + 18 + 18 + 120, all PASS;
- 270/270 world_3 plans lawful and unchanged;
- earlier stages unchanged in their counts.

Nothing goes to the Builder. No row lacks a test, so nothing goes to the Spec Tester.
