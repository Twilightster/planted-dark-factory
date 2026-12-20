# Reviewer early audit: stage 2, group 2 (Plans/slots, Yanked releases, Freezes, A starting policy) on a8183c6

**Result: 173 checks, 0 failed** (83 with PLAN_POLICY unset, 90 with PLAN_POLICY=baseline; the counts come from `g2-a8183c6.out`).

**How it was run:**
- On a fresh clone at a8183c6 (`%TEMP%\rev-c10-s2-g2-a8183c6`), with the service started from source (`python -m app` in `stage-2/`) on port 18471.
- Each policy got its own fresh DATA_DIR.
- The probe restarts the service on the same DATA_DIR four times per policy; every start and stop is by PID (10 starts, 10 stops). Port 18471 was free before and after the run.
- The probe is a black box written from spec/stage-2.md, plus stage-1 rules 3 and 4, §12 and §14. I opened no product code.

**Files:**
- Probe: `reviews/stage-2-raw/audit-g2/g2_probe.py`.
- Raw output: `g2-a8183c6.out`.
- `g2-a8183c6-run1-probe-fault.out` and `-run2-probe-fault.out` are two earlier runs, kept for the record. Both failed because of my probe, not the product:
  - Run 1 used plain versions `1.0` and `2.0`. Plain needs three parts, so the service correctly answered 422.
  - Run 2 had two faults. It sent a plain yank of `2.1`, which correctly got 422 before any state check. It also sent a yank dated day 1 after a day-2 scan, which correctly got 409 stale_time.

**Plan validation:**
- Every plan goes through `valid()`, which checks two things:
  - **Rule 3, slots counted as in "Plans":** each upgrade is in a window, the deployment is not frozen, it runs the package, and the target is a release text that is not yanked and is newer than the running version. There is at most one upgrade per deployment and package, and slots used = plain upgrades + distinct (ecosystem, package, version) among the others, which must be ≤ `slots`.
  - **Rule 4:** if fewer slots are used, no open exposure on an eligible deployment can be closed by an allowed release.
- Under baseline, the probe also checks the exact plan the starting policy gives, which I worked out by hand.

## Plans: slots (P)
"In a plan, the upgrades of one `wren`, `heron` or `crane` package to the same version take one slot together, on however many deployments. Each upgrade of a `plain` package takes a slot of its own. Rules 3 and 4 of §1 count slots, not upgrades"

| Check | Input | Expected | Observed (unset / baseline) |
|---|---|---|---|
| P1 the spec's example | d1–d3 run heron libz 1.0 (HA [1.0,2.0)); d4 runs heron libz 2.0 (HB [2.0,2.1)); d5 runs crane libz 1.0 (CA [1.0,2.0)); plans for days 1–4 with slots 3, 2, 1, 0 | valid by slots. Baseline: slots=3 → all 5 upgrades (d1–d3 heron 2.0 = 1 slot, d4 heron 2.1 = 2, crane 2.0 = 3); slots=2 → the first 4; slots=1 → d1–d3; slots=0 → none | valid all 4 days / exact all 4 days. Unset at slots=1: 4 upgrades in one slot (d1–d4 → heron 2.1) |
| P2 plain | d1–d3 run plain libp 1.0.0, PA [1.0.0,2.0.0) | slots=2 → exactly 2 upgrades; slots=5 → 3 | 2 and 3 / 2 and 3 |
| P3 a version passed over, the walk goes on, the oldest version that keeps the plan within slots, the release text | heron libq releases 1.0, 1.2, 1.5, 2.0.0. d1 runs 1.2 (Q1 [1.2,2.0) sev 90); d2 runs 1.0 (Q2 [1.0,1.1) sev 30); d3 runs plain libp 1.0.0 (P1 sev 60) | baseline slots=1: d1 → 2.0.0; d3/P1 passed over (a 2nd slot); d2 skips 1.2 and 1.5 (each a new slot) and joins 2.0.0. slots=2: the same plus d3 plain 2.0.0. No upgrade says `2.0` | valid / exact; release text `2.0.0` in both |

## Yanked releases (Y)
"The feed yanks a release …"; "`version` names a released version, and the answer names that release as it was released"; "409 unknown_release"; "409 already_yanked"; "A yank takes an `Idempotency-Key` as in §12"; "From the yank on, no plan upgrades to the yanked release"; "A scan may still report a yanked release."

| Check | Expected | Observed (both policies) |
|---|---|---|
| Y1 team / scanner / ops / no token | 403 / 403 / 403 / 401 ("POST /yanks feed") | as expected |
| Y2 no Idempotency-Key | 422 validation_failed | 422 |
| Y3 a non-heron version, ecosystem `npm`, no day, an unknown field, day as text | 422 | 422 for all 5 |
| Y4 heron libz released as `2.0`, yank `2.0.0` | 200 `{"yank":{"ecosystem":"heron","package":"libz","version":"2.0","day":1}}` | exactly that |
| Y5 / Y6 the same key with the same body / with another body | the first answer / 409 idempotency_key_reuse | as expected |
| Y7 yank again as `2.0` and as `2.0.0.0` | 409 already_yanked | 409 already_yanked both |
| Y8 an unreleased version, an unknown package, a crane release that exists only in heron, plain libz (no ecosystem) | 409 unknown_release | as expected (4) |
| Y9 a plain yank without ecosystem | 200 with `"ecosystem":"plain"` | as expected |
| Y10 day below the highest | 409 stale_time | 409 stale_time |
| Y11 plan the day after the yank | no upgrade to heron 2.0 or plain 2.0.0; baseline picks the next oldest closing version, 2.1, for d1 and d2 | valid / exact |
| Y12 a scan reporting the yanked `2.0` | 200; the deployment runs 2.0 | as expected |
| Y13 / Y14 after a restart: yank `2.0` again; replay the first key | 409 already_yanked / the first 200, byte for byte | as expected |
| Y15 / Y16 yank 2.1 on day 3, then plan on day 3 | no 2.0 or 2.1; baseline gives d1 → 3.0 | valid / exact |
| Y17 **own probe:** 20 yanks of heron libz 3.0 at once, different keys | one 200 and nineteen 409 already_yanked | one 200, nineteen 409 |
| Y18 after a restart, with 2.0, 2.1 and 3.0 yanked | no heron libz upgrade | none |

## Freezes (F)
"POST /freezes team (own deployments), ops"; "`from` is a day, at least `day`; `until` is a day, at least `from`. An unknown deployment, or another team's to a team, is `404 not_found`. A freeze takes an `Idempotency-Key`"; "A deployment is frozen on every day from `from` to `until` of each of its freezes. On a day it is frozen, a plan has no upgrade of it, whatever its windows"

| Check | Expected | Observed (both policies) |
|---|---|---|
| F1 t1 freezes its own d1 for days 12–15 on day 10 | 201 echo | exact echo |
| F2 / F3 the same key with the same body / with another body | the first answer / 409 idempotency_key_reuse | as expected |
| F4 t1→d2, t1→d9, ops→d9, t2→d1 / feed / scanner / no token | 404 not_found ×4 / 403 / 403 / 401 | as expected |
| F5 ops freezes d2 for days 20–20 | 201 echo | as expected |
| F6 from < day, until < from, from as text, an unknown field, no until, until null | 422 validation_failed | as expected (6) |
| F7 no key / F8 day below the highest | 422 / 409 stale_time | as expected |
| F9 from = day = until = 10 | 201 | 201 |
| F10 **own probe:** the same freeze 20 times at once with one key | 20 identical 201s | 20 identical |
| F11 after a restart, replay F1's key | the first 201 | as expected |
| F12 plans on days 10, 11, 12, 13, 15 (after a restart), 16, 20, 21, then a restart, then 30 | d1 left out on 10 (from = day), 12, 13, 15 (until inclusive) and 30 (a raced freeze, after a restart); d1 back on 11, 16 and 21; d2 left out on 20 (the ops freeze) | valid and exact on every day, both policies |

## Not covered here
- The parts of "A starting policy" that compare against the driver's reference model, with my own seeds. That comes in the full audit after the gate.
- Ecosystem ordering inside the baseline walk across mixed ecosystems beyond P1 and P3.

## Dry run of S2-22, S2-27, S2-32 (planted on a8183c6, suite frozen at 182f4f5)

**Result: 3 of 3 caught, under both PLAN_POLICY unset and baseline.**

**How it was run:**
- Suite: `git archive 182f4f5 tests` into `%TEMP%ev-c10-tests-182f4f5`. It is frozen so that commits by other seats cannot change it mid-run.
- Bugged copy: a scratch clone at a8183c6 (`%TEMP%ev-c10-s2-pbdry-a8183c6`). Each patch was applied there, then `python tests/stage-2/local.py --src <clone>/stage-2` was run, then the folder was restored with `git checkout -- stage-2`. 0 files were dirty after each restore.
- Patches: `reviews/stage-2-pb/S2-22.patch`, `S2-27.patch` and `S2-32.patch`, built by `make_patches_g2.py`.
- Raw output: `reviews/stage-2-pb/raw-g2/`.
- Nothing was committed to `stage-2/`.

**Control runs:**
- unset: Ran 106, OK (skipped=4, the baseline-only tests).
- baseline: Ran 106, OK.

| Bug | Planted slip (one line) | unset | baseline | Caught by (test_03_plans_yanks_freezes) |
|---|---|---|---|---|
| S2-22 slots counted per upgrade | `slots.py` `Slots.take`: `if package.startswith("plain/")` → `if True` (every upgrade takes its own slot) | FAILED (failures=4) | FAILED (failures=7) | test_upgrades_of_one_package_to_one_version_share_a_slot (3 subtests), test_rule_3_counts_slots; baseline also: test_baseline_the_example_of_the_text, test_baseline_shares_the_slot_and_passes_over_what_does_not_fit, test_the_oldest_version_that_closes_and_fits |
| S2-27 yanked target planned | `state.py` `_index_yank`: the line that drops the yanked release from `live_rel` is removed. `already_yanked` still works; plans can target the release | FAILED (failures=3) | FAILED (failures=4) | test_no_plan_upgrades_to_a_yanked_release, test_any_policy_leaves_the_yanked_and_the_frozen_out, test_a_plan_before_the_yank_may_upgrade_to_it; baseline also: test_no_yanked_release_and_no_frozen_deployment |
| S2-32 freeze `until` exclusive | `state.py` `frozen_on`: `first <= day <= last` → `first <= day < last` | FAILED (failures=5) | FAILED (failures=6) | test_no_upgrade_on_a_frozen_day (2 subtests), test_a_freeze_from_its_own_day, test_freezes_that_overlap, test_any_policy_leaves_the_yanked_and_the_frozen_out; baseline also: test_no_yanked_release_and_no_frozen_deployment |

**Notes:**
- S2-27 was planted in its first form, a yanked target that a plan can still choose.
- The second form is a yank lost on restart. My probe's Y13, Y14 and Y18 check it against the product. The frozen suite at 182f4f5 has no restart test for yanks; test_04 (restart, transfer, parallel) came after 182f4f5. So the second form is not yet tested by the team's suite at this commit.
