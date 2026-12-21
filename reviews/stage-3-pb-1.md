# Reviewer step 3: planted bugs 1–4 of stage 3 on a frozen clone of 234c93a

**Asked:** Lead af6e403f. The four bugs are PB1 on S3-02, PB3 on S3-12, PB7-alt on S3-19 and PB7 on S3-23, run under the default policy.

**Clone:** `%TEMP%\rev-c10-pb-s3-234c93a`, a fresh clone with HEAD at 234c93a. `tests/stage-3` was taken from 848e929, which is 127 tests including test_06_ways. The repo itself was not touched.

**Method:**
- `plant.py <PB> <stage-3/app>` makes one small edit. The anchors were re-made for the 234c93a tree from the dry-run plants in `neutral-g2/pb-dry/plant.py`. Each anchor matched exactly once.
- Each bug was planted alone. Two sets of tests ran on the bugged copy:
  1. **Shipped:** `harness run --track exposure --repo <clone> --stage 3` in host mode. The harness reads the working tree. Its stage 1, 2 and 3 lines are recorded here.
  2. **Team:** `python tests/stage-3/local.py --src stage-3`, which starts the service from source on a free port with fresh data. It ran under the default policy (`ride`, PLAN_POLICY unset), with `STAGE1_SRC` and `STAGE2_SRC` set to the clone's folders.
- After each bug, the clone was restored with `git checkout -- stage-3`. "dirty after restore: 0" was printed every time.
- Earlier stages' own tests are left for the verdict, as my seat's rule says.
- **Controls on the same code, unbugged:**
  - the harness gave stages 1, 2 and 3 pass in the gate (`stage-3-gate-234c93a.md`, 437a536);
  - tests/stage-3 gave 127 OK under default in the audit (`stage-3-audit.md`, 6fdb3a9), from the same clone setup.

**Raw output:** `reviews/stage-3-raw/pb-234c93a/`. For each bug:
- `<PB>.patch`;
- `<PB>-harness.txt` and `<PB>-harness-stage-{1,2,3}.log`;
- `<PB>-team-default.txt` and `<PB>-team-default-full.txt`.

Also there: `runs.txt` (console) and `counts.txt`.

**One retry, my own:** the first PB7-alt run did both sets in one 295 s call. The harness took 4 min on that copy, so my limit cut off the team run before it started; it is kept as `PB7-alt-team-default-try1-cut-by-my-timeout.txt`. I then checked that the plant was still in place (same diff as `PB7-alt.patch`) and ran the team set alone. For PB7, the two sets ran as separate calls.

## Results

| # | Row | Planted bug (file) | Shipped harness s1 / s2 / s3 | Team, default (127) |
|---|---|---|---|---|
| PB1 | S3-02 "a list of up to 10 requirements" | `requires.py`: `len(value) > MOST` → `> MOST + 1`, so 11 entries are accepted | 8 passed / 12 passed / 6 passed: **not caught** | **caught**, failures=1 |
| PB3 | S3-12 top-level, "without repeats" | `requires.py`: `via` also names a non-top-level package on the path (mid in the diamond) | 8 / 12 / 6 passed: **not caught** | **caught**, failures=4 |
| PB7-alt | S3-19 "so does every requirement on an upgraded package" | `rule3.py` `required_by`: `for other in sorted(req_by…)` → `for other in ()`, so requirements on the package are never checked | 8 / 12 passed / **2 failed, 4 passed**: **caught** | **caught**, failures=37 |
| PB7 | S3-23 "With two slots no set fits" + "carried out at the same time" | `rule3.py` set search ignores the slot count (`if left < 0` → `if False`), and `policy_start.py` then adds only the upgrades of the set that fit, leaving part of a set | 8 / 12 / 6 passed: **not caught** | **caught**, failures=16 |

### Tests that caught each bug

**PB1 (1 test):**
- `test_01_requirements.UpToTen.test_eleven_requirements_are_refused_and_nothing_is_released`

**PB3 (4 tests), all in `test_02_via.Via`:**
- `test_a_chain_and_two_paths_name_the_top_once`
- `test_a_cycle_has_no_top_level_package`
- `test_a_long_chain`
- `test_only_packages_the_deployment_runs_carry_a_path`

**PB7-alt, shipped (2 tests):**
- `test_sample.py::test_an_upgrade_keeps_what_requires_it_working`
- `test_sample.py::test_a_small_quarter_with_requirements_adds_up`

**PB7-alt, team (37 tests):**
- test_03_plans:
  - `AfterASet` ×4
  - `Example` ×10
  - `PerDeployment` ×2
  - `RuleThree` ×3:
    - `test_an_upgrade_may_not_break_a_requirement_on_its_package`
    - `test_the_boundaries_of_the_requirement_on_the_upgraded_package`
    - `test_an_upgrade_of_a_client_makes_way_for_the_next`
  - `Sets` ×5
- test_05:
  - `Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
  - `Transfer` ×2
- test_06_ways:
  - `Bridge` ×3
  - `Bundle` ×4
  - `Fit` ×2
  - `Guard.test_every_set_that_can_be_added_is_in_the_plan`

**PB7, team (16 tests):**
- test_03_plans:
  - `AfterASet.test_two_slots_hold_neither`
  - `Example` ×4:
    - `test_one_slot_and_no_slot`
    - `test_two_slots_in_plain`
    - `test_two_slots_leave_the_exposure_open`
    - `test_two_slots_then_three_on_the_next_day`
  - `PerDeployment` ×2
  - `RuleThree.test_a_requirement_of_the_upgraded_package_must_hold`
  - `Sets` ×2:
    - `test_one_slot_is_not_enough_for_the_set`
    - `test_two_slots_in_plain`
- test_05:
  - `Restart.test_the_past_and_the_requirements_survive_a_hard_kill`
  - `Transfer` ×2
- test_06_ways:
  - `Bridge.test_two_slots_move_only_what_rule_3_allows_alone`
  - `Bundle` ×2:
    - `test_a_set_is_not_copied_to_a_deployment_it_breaks`
    - `test_no_part_of_a_set_beside_a_single_upgrade`

## Counts (bugs 1–4)
- **Caught by the tests that came with the job (harness, stage 3):** 1 of 4 (PB7-alt).
- **Caught by the team's tests (tests/stage-3, default):** 4 of 4.
- No bug went uncaught by every test, so nothing goes to the Spec Tester from this slice.

Next: PB4, PB5, PB6 and PB8 when the Lead sends them.
