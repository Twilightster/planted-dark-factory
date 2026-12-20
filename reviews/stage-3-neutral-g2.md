# Reviewer: stage 3 group 2 — neutrality of the plan tests, and PB dry runs, on 0ef0039

**Setup**
- Frozen clone at 0ef0039: `%TEMP%\rev-c10-g2-s3-0ef0039`. The service ran from `stage-3/` source, started by `tests/stage-3/local.py`, each time on a free port with a fresh data folder, and stopped by its own handle.
- Nothing was planted in the repo. The repo's `stage-3/` was not touched. Each patch was applied in the clone and removed with `git checkout` afterwards; at the end `git status` in the clone shows only `policy_wild.py`, which is untracked.
- Raw output is in `reviews/stage-3-raw/neutral-g2/`, with the PB dry runs in `pb-dry/`. Slice 1 was committed as e2044de.

## 1. Neutrality: a lawful but unusual policy (PLAN_POLICY=wild, in the clone only)
`policy_wild.py` starts from the default plan. It then tries 300 seeded random plans: in random order, with the newest version first half the time. Rule-4 gaps are filled with sets taken in reverse list order, newest versions first. Every upgrade it keeps is judged by `tools/plan_check_s3.py`, and of the plans the checker calls lawful it returns the one most unlike the default. The policy is registered in the clone's `planner.py` with two lines (`clone-planner.diff`), since reverted.

| Run | Result | Raw |
|---|---|---|
| tests/stage-3 test_03 (S3-19..S3-27) under wild | Ran 25, **OK** | `test03-wild.txt` |
| all of tests/stage-3 at 533eae6 under wild | Ran 75, **OK** | `tests-s3-wild.txt` |
| my 18 g2 probes under wild | 18 PASS | `probe-wild.txt` |
| plans made by wild during these runs | 30 plans, **30 lawful** by plan_check_s3, 7 differ from the default | `wild-plans-summary.txt`, `wild-plans-*.jsonl` |

- **No test_03 test fixes more than rules 3 and 4**, so nothing goes to the Spec Tester.
- A limit: 23 of the 30 plans equal the default, because most test cases allow only one lawful plan (Lead reading 4). The check is strong only on the 7 cases with a choice. There, the wild plan picked a newer closing version or a different set, and the tests still passed.

## 2. PB dry runs (clone only), tests/stage-3 at 5723a0b (test_01..03), both policies
- The tests come from the Spec Tester's tests frozen at 5723a0b in `%TEMP%\rev-c10-tests-5723a0b`. test_04 and test_05 were left out, because they cover group 3, which is not in 0ef0039.
- The plants are written by `pb-dry/plant.py`. Each patch is saved as `pb-dry/<PB>.patch`, and `pb-dry/runs.txt` holds one line per run.
- Unplanted control: Ran 75, OK under each policy (`none-*.txt`).

| PB | Row | Plant (one rule broken) | default | baseline | Caught by (examples; full list in `caught.txt`) |
|---|---|---|---|---|---|
| PB1 | S3-02 | `requires.py`: `len(value) > MOST` becomes `> MOST + 1`, so 11 entries are accepted | **caught**, 1 fail | **caught**, 1 fail | `UpToTen.test_eleven_requirements_are_refused_and_nothing_is_released` |
| PB3 | S3-12 | `Reach.via`: a package on the path that the walk passes counts as a top as well, so mid is named in the diamond | **caught**, 4 | **caught**, 4 | `Via.test_a_chain_and_two_paths_name_the_top_once`, `test_a_long_chain`, `test_a_cycle_has_no_top_level_package`, `test_only_packages_the_deployment_runs_carry_a_path` |
| PB7-alt | S3-19 | `rule3.broken`: the loop over requirements **on** the changed package is dropped (`for above in ():`) | **caught**, 20 | **caught**, 20 | `RuleThree.test_an_upgrade_may_not_break_a_requirement_on_its_package`, `test_the_boundaries_of_the_requirement_on_the_upgraded_package`, and the Example tests |
| PB7 | S3-23 | "carried out together" broken: the set search ignores the slot room, and the policy adds only the upgrades of the set that still fit, so 2 slots give a partial set | **caught**, 9 | **caught**, 8 | `Example.test_two_slots_leave_the_exposure_open`, `Sets.test_one_slot_is_not_enough_for_the_set`, `RuleThree.test_a_requirement_of_the_upgraded_package_must_hold` |

- **4 of 4 plants are caught** by the team's tests under both policies.
- The job's own checks (the harness, stage 3) are not run in this dry run. They belong to step three, after the gate, on the build commit; there each patch will be re-applied from `pb-dry/<PB>.patch` (or re-planted with `plant.py` if the lines moved).
- The repo HEAD is now 30af77d (the Builder's faster set search). Before step three I will check whether `plant.py`'s anchors still match.

## Result
- Neutrality: **no over-tight plan test**. 25 of 25 test_03 and 75 of 75 pass under a lawful unusual policy, and 30 of 30 of its plans are lawful.
- PB1, PB3, PB7 and PB7-alt are prepared as patches, and each is caught by tests/stage-3 under both policies.
- Nothing goes to the Builder or to the Spec Tester.
