# Spec Tester — notes and state

Read this first in a fresh session, then the room and `git log`.

## Stage 1 — state

Tests are complete for stage 1 and committed (177 tests, groups 1-9). Reference model and
driver are committed in `tools/` (the Lead asked for that place, not `stage-1/model`).

| piece | commit | tests |
|---|---|---|
| RULES.md rows S1-01..S1-69, HR and PB marks, first readings in DECISIONS.md | e3ecc6d | |
| group 1: helper `api.py`, health, reset, callers, tokens, days, keys | 0ef4ed2 | 35 |
| group 2: releases, advisories, exploited, versions, ranges, names, ids; `local.py` | f802bd8 | 28 |
| group 3: scans, deployment record, changes | 2278252 | 17 |
| group 4: exposures, listing, limit, after | d57e628 | 30 |
| group 5: plans, summary | 6cd0e9d | 23 |
| group 6: check order, keys on the seven POSTs, unnamed routes, parallel | 09b2ca5 | 29 |
| group 7: restart with a hard kill, export/import | a42ab7f | 7 |
| TEST_PLAN.md, `make_plan.py`, readings of groups 4-7, this file | 6e1a1f3 | |
| group 8: full §2 volume, 50 in flight within 1 s, reset/import within 10 s; the Lead's PB set in RULES.md | a7c3ef1 | 5 |
| reference model `tools/model_s1.py` (spec text only, §14 policy, rule 3/4 judge) | 97bd197 | |
| driver `tools/drive_s1.py` | c16ed41, 8521d79, e100b1a | |
| Reviewer's audit: stalled bodies (group 9, A27), own export altered (group 7) | a672b07 | 2 |
| connect retried when client ports run out (WinError 10048), volume build on 8 kept connections | e5effe4 | |
| driver: tie step, `--module`, first answers forgotten on reset; `SERVICE_MODULE` for runner and restart tests | f7d526d | |

Last full runs, all against Builder commit 57a2c59 (snapshot): 176 of 176 pass with
`python -m app` (PLAN_POLICY unset = baseline, and PLAN_POLICY=baseline), and 176 of 176
with the gain policy (`SERVICE_MODULE=app.policy_boot PLAN_POLICY=gain`). No exact-plan
test fails under gain: the tests pin a plan only where rules 3 and 4 leave one plan.

Mind: `python -m app` knows only `baseline`; any other PLAN_POLICY name silently gives the
baseline plan there. The improved policies load only through `python -m app.policy_boot`.
My first "gain" driver runs (reported with e100b1a) were therefore baseline runs.

Driver against 57a2c59: baseline seeds 1-16, 1,920 steps, 0 differences; real gain
(`--policy gain --module app.policy_boot`) seeds 300-315, 1,920 steps, 0 breaches of
rules 3 and 4. With a fault planted in the model (`../st-work/plant.py <name>`) the driver
finds: fix_by band at 90, text order of versions, overdue on the deadline day, newest
instead of oldest closing version, day rising on a refusal, and since f7d526d the
tie-break after the weight (14 of 30 sequences, seeds 11-40).
Driver faults found and fixed so far: retry of a key from a parallel batch whose winner is
the service's choice; first answers kept across a reset.

This machine runs out of client ports when all seats test at once (14,700 of 16,384 in
use): a connect then fails with WinError 10048 before anything is sent. Not a product fault.

Since Builder 206d71e `python -m app` wires every policy in (planner.POLICIES: baseline,
gain, ahead, odds, spare, fade; unset = DEFAULT = ahead); SERVICE_MODULE is no longer needed.
Against Builder 7b57831 through `python -m app`: 176 of 176 under unset, baseline, gain,
ahead, odds, spare and fade, each run alone or two side by side. Three suites side by side
made test_08 "fifty in flight" take 1.01 s once under unset; alone it passes.
`python tools/time_plans_s1.py --src stage-1` (ff25908): six rounds of 50 in flight at the
full volume under unset: slowest POST /plans 0.677 s, slowest of all 0.787 s.
Driver on 7b57831: `--policy unset` (service started without PLAN_POLICY, rules 3 and 4)
seeds 400-415, 1,920 steps, 0 differences; baseline seeds 500-515, 1,920 steps, 0. Unset
really is another policy: 3 of 6 sequences differ from the section 14 plan.

ac66e72: 177 tests now. Planted on c22343c (scratch copies `../st-work/pb-s24`, `pb-s47`,
`pb-s59`, `pb-6`): S1-24 body before permission, S1-47 reopened keeps old dates, S1-59
exploited < d, all caught by tests and driver; the Reviewer's PB6 (POST /plans without the
lock) is caught by the new `test_08 ... test_4b_twenty_plans_a_day_at_once_give_one_plan`
(3 runs of 3). Results: `reviews/stage-1-pb-hr.md`. 177 of 177 pass on 7b57831.
Owed to me: the Reviewer's recheck of the PB6 test.

## How to run

- Against a running service:
  `BASE_URL=http://127.0.0.1:<port> python -m unittest discover -s tests/stage-1`
- Start the service from source on a free port with a fresh data folder, run, stop it:
  `python tests/stage-1/local.py [--src stage-1] [--pattern "test_04*.py"] [--limit 240] [--out <file>]`
- The restart tests in `test_07` start their own service from `SERVICE_SRC` (default
  `stage-1` at the top of the repo); `local.py` sets it to `--src`.
- Rule-to-test list: `python tests/stage-1/make_plan.py` rewrites TEST_PLAN.md and prints
  the rules no test names.
- Model self-check: `python tools/model_s1.py`
- Driver against a running service started with PLAN_POLICY=baseline:
  `python tools/drive_s1.py --url http://127.0.0.1:<port> --seed 1 --sequences 20`
  (any other policy: add `--policy <name>`, plans are then checked against rules 3 and 4 only)
- Driver starting the service itself (free port, fresh data folder, restarts in the middle):
  `python tools/drive_s1.py --src stage-1 --seed 1 --sequences 20 [--steps 120] [--limit 240]`
  Exit 0 no difference, 1 differences, 3 time limit. Sequence k uses seed + k.
- Another policy than baseline: tests `SERVICE_MODULE=app.policy_boot PLAN_POLICY=gain python
  tests/stage-1/local.py --src stage-1`; driver `--policy gain --module app.policy_boot`.

## How I work here

- I run against a snapshot of a Builder commit, never the shared working tree:
  a new folder `../st-work/src-<hash>` filled by `git archive <hash> stage-1 | tar -x -C ...`.
  Run output goes to `../st-work/run*.txt`.
- I add my own files by their path and commit with `git -c user.name="Spec Tester" commit ... -- <paths>`.
- Every test names its RULES.md rows in a comment on its `def` line; TEST_PLAN.md is made from that.
- Expected values are worked out twice from the spec text before the commit.

## Open points

- Plans: an exact plan is asserted only where the rules leave one plan possible
  (DECISIONS.md). A test that grades how good a plan is belongs to the simulator, not here.
- The driver compares a refusal by its code and a success by its parsed JSON; plan
  upgrades are compared as a set (the text gives them no order). It leaves out what the
  text leaves open: unnamed methods, unknown paths without a token, a bad limit/after
  together with an unknown deployment_id.
- Readings the Lead has not ruled on are listed in DECISIONS.md under "(Spec Tester)".

## Team check (tools/check_s1.py)

- `python tools/check_s1.py --src stage-1 --out <file>`: tests with PLAN_POLICY unset and
  =baseline, driver unset (seed 400, rules 3 and 4) and baseline (seed 500, section 14 plan),
  8 sequences each, plan timing at full volume (6 rounds). Suite and driver run side by side,
  timing alone. Part limits 118 / 100 / 120 s, whole run 290 s. Exit 0 pass, 1 fail, 3 time.
- The header names the commit and says when the stage folder holds uncommitted changes: then
  the result is for the working tree, not for the commit. For a clean commit pass a snapshot
  folder (git archive) as --src.
- First run, HEAD 58cdcf2 plus the Builder's uncommitted exposures.py and state.py: 5 of 5
  PASS in 178 s; 177 tests both ways; slowest POST /plans 0.641 s, slowest of all 0.735 s.

## Stage 2 — state (updated at ff2506b)

- Handoff: Lead message 05c5367b (RULES rows, tests/stage-2, tests/stage-1 on stage-2). Reported.
- RULES.md "## Stage 2": S2-01..S2-49 (686205f). HR: S2-08, 14, 17, 18, 20, 21, 22, 27, 32, 33,
  45, 48. PB proposed: S2-08, 14, 18, 21, 22, 27, 32, 33.
- tests/stage-2 (124 tests): test_01 ecosystems (5df960b), test_02 versions (fab1bbd), test_03
  plans, yanks, freezes (182f4f5), test_04 restart, transfer, stage-1 import, parallel (3b42ab5),
  test_05 dashboard in Chromium at 390 and 1280 px (bae31f7). TEST_PLAN stage 2 from
  `python tests/stage-2/make_plan.py` (ff2506b): 49 rules, none without a test.
- Run: `python tests/stage-2/local.py --src stage-2 [--pattern "test_0N*.py"] [--limit 270]
  [--out file]`, and with PLAN_POLICY=baseline. test_05 needs Playwright with Chromium.
- On stage-2 at ad7e5f9 (snapshot ../st-work/src2-ad7e5f9): 124 OK (4 baseline-only skipped)
  in 70 s; baseline 124 OK in 66 s.
- tests/stage-1 on stage-2: `python tools/s1_on_later.py --src stage-2` (ff2506b). 177 run, 48
  fail, all on the added `ecosystem` field (47 pass with the field filtered out, the 48th is the
  restart test on its own service). 49 lines in DECISIONS.md.
- Open: reference model and driver for stage 2 / world_2, only when the Lead sends it. The
  dashboard tests were checked against a build without a dashboard, not against planted faults.
- Files I may open: spec/stage-2.md, test/world_2.py and the stage 1 files. Not stage 3 or 4.

## Stage 2 — model and driver (updated at 295c6cf)
- tools/model_s2.py (b82a518): subclass of the stage-1 model; `python tools/model_s2.py` runs the hand-worked self-check.
- tools/drive_s2.py (f654a39, 295c6cf): `python tools/drive_s2.py --src stage-2 --src1 stage-1 --seed N --sequences K [--policy baseline|unset] [--limit 240]`.
  Every fourth seed begins with a stage-1 takeover (needs --src1). Exit 0 none, 1 differences, 3 time limit.
- Runs on a snapshot of 12967f6 (../st-work/drv2-12967f6): baseline seeds 1-8, 100-113, 400-415 and default seeds 200-213, 500-515: no difference (outputs ../st-work/drv2-run*.txt).
- Two faults of the driver itself fixed before the first commit: GET /yanks expected 404 (a wrong method on a named path may be 404 or 405, DECISIONS line 37); a tally read `ecosystem` from a stage-1 plan.
- Sanity check (../st-work/mutant_s2.py, outside the repo): a model that forgets yanks, counts each upgrade a slot, forgets freezes, or turns the wren numeric rule round each shows differences.
- Not driven: the dashboard; a bad `ecosystem` together with another bad query parameter (the status is not set by the text); two writings of one version released in parallel (which text wins is the service's choice).

## Stage 2 — rerun and two gap tests (after 42b22dd)
- Driver on a snapshot of 31085ad (../st-work/drv2-31085ad): baseline seeds 600-607 and default seeds 700-707, 960 steps each, --limit 240: no difference (../st-work/drv2-run5-*.txt).
- test_04 `Parallel.test_two_writings_of_one_version_at_once` (S2-48, S2-08, S2-43) and test_01 `ExposureFilter.test_a_bad_value_beside_another_bad_parameter_is_422` (S2-05). No new rule. tests/stage-2: 127 tests, OK on 31085ad under both policies.

## Stage 2 — test_02 plan checks loosened to the text (after dabe00d)

- Lead 11fa2255: seven test_02 tests pinned the whole plan under the default policy; the text allows an
  extra upgrade that closes nothing (rule 3, rule 4, "the service's decision"). Fixed in a1b10e0:
  `Planned.plan_closes(slots, closing, others)` — exact under PLAN_POLICY=baseline, rules 3 and 4 otherwise.
  `others` (every other upgrade rule 3 allows) worked out twice by hand per case from the version order.
- Runs on a snapshot of 4ee3e91 (`../st-work/src2-4ee3e91`): default 127 OK (4 skipped), baseline 127 OK,
  PLAN_RIDE=always 127 OK (4 skipped). A first baseline run beside two others had one browser error
  (net::ERR_ADDRESS_IN_USE on the tests' own machine); alone it passes. Do not run three suites at once.
- Not audited: the exact-plan checks of test_01, 03, 04, 05 against policies other than the three run here.

## Stage 2 — audit of the exact-plan checks in test_01, 03, 04, 05 (after 03e8298)

- Tool: `tools/wild_s2.py` (79b32eb) — my model behind HTTP; each plan is the lawful plan (Model.judge:
  rules 3 and 4, slots as in "Plans") farthest from the starting plan among 400 seeded random ones.
  Run: start it on a free port, then in tests/stage-2 `BASE_URL=http://127.0.0.1:<port> python -m unittest <modules>`.
- It bites: the test_02 of dabe00d fails 8 of 8 exact-plan checks against it (test_plain too, which
  PLAN_RIDE=always did not catch); the test_02 of a1b10e0 passes.
- test_01 and test_03 pass against it on seeds 0-5 (58 tests, 4 baseline-only skipped); test_04 Parallel's
  plan checks pass on seeds 1-3 (its failures there are the model server's own: answers over 1 s and refused
  connections with 50 at once). So no check of test_01/03 pins more than rules 3 and 4 do: no change.
- test_04 Restart, Transfer, FromStage1 (own service, export/import: not runnable against the tool) by hand:
  day 8 (5 upgrades take 4 of 5 slots; every pair has one newer release not yanked; d3 has no window),
  days 9, 12, 13 (one deployment with a window and no freeze, one newer release not yanked), the stage-1
  takeover days 10, 11, 12 (9.9.9 the only newer release not yanked), the fresh fleet (2.0 only), the kill
  test (every version inside the range is yanked; the check takes any later one). All forced: no change.
- test_05 has no plan check.
- Limit of the audit: the judge reads rule 4 as the driver does; a random search can miss a rare lawful plan.
- Alone, one at a time, on the 4ee3e91 snapshot: default 127 OK (4 skipped), baseline 127 OK,
  PLAN_RIDE=always 127 OK (4 skipped).

## Stage 3 — rows (RULES.md "## Stage 3", S3-01..S3-42)

- Written from spec/stage-3.md alone; stage-3/ product code not opened. 12 HR, 8 PB proposed.
- Timeline T (in RULES intro) carries every as_of example: (d1,L9) opens day 2, fix_by 9; via api -> libz on
  day 4; exploited day 5; criticality 4 from day 6; overdue from day 10; closed day 12. Risk 285, 2850, 3800, 19000.
- The libz/api/worker example: the triple is the only lawful non-empty set, so 3 slots force it and 2 force [].
- Next: tests/stage-3 in slices: 01 requirements and record; 02 via; 03 plans; 04 as_of; 05 stage-2 import,
  restart, parallel; then TEST_PLAN stage 3 and tests/stage-1, tests/stage-2 unchanged against stage-3.
- Stage-2 export for the import test: start stage-2/ from source (final, never edited), build, export.

## Stage 3 — tests/stage-3 state (21 Dec)

- Committed: c39eaa4 (01), 71c492b (02), 533eae6 (03 + order test), 3db8b78 (04), 4233bd1 (05),
  then make_plan.py and the TEST_PLAN stage-3 part. 111 tests, every S3 row has a test (S3-42 elsewhere).
- test_05 on the product at 6ccc318: 4 pass, 8 fail only on as_of (not built). With as_of switched off
  (../st-work/run_t05_nopast.py) the restart and transfer logic passes: keyed repeats, plan [] then the pair.
- A lone upgrade that fills the slots is lawful under rules 3 and 4 (rule 4 only bars FEWER than slots), so
  exact plans need every other upgrade barred: web 1.1.0 requires core >= 2.0.0 in test_05 for that reason.
- Open: rerun all of tests/stage-3 (default and PLAN_POLICY=baseline) once as_of and the import are committed;
  S3-42 (tests/stage-1 and tests/stage-2 unchanged against stage-3, one DECISIONS line per changed case);
  the model and driver when the Lead asks.

## Stage 3 — tests handed over (21 Dec)
- Report sent to Lead and Builder (message f444fdca): commits c39eaa4, 71c492b, 533eae6, 3db8b78, 4233bd1, 5723a0b, df28623, 9f43c39.
- Product 30af77d, default policy: 111 run, 81 pass, 30 fail, all on `as_of` or the import floor (22 in test_04, 8 in test_05). Not built yet, so no verdict.
- S3-42 done (9f43c39): stage-2 127 run / 13 fail, stage-1 177 run / 48 fail (25 on the stage-2 field alone, 22 also on via or requires, 1 restart test with its own service); 37 DECISIONS lines.
- Open: re-run tests/stage-3 under default and PLAN_POLICY=baseline once as_of and the import floor are committed; the baseline_only stage-2 tests (4 skipped) not yet run against stage-3 under PLAN_POLICY=baseline; model and driver when the Lead asks.
- Snapshots and outputs: ../st-work/src3-d61d1a9, on-s3-t2-b, on-s3-t1-eco, s3-all-d61d1a9.txt.

## Stage 3 — model and driver (21 Dec)

- tools/model_s3.py (b8ee510, 2647527): on model_s2; requires, via, the past (a copy of deployments,
  exposures, advisories kept whenever the highest accepted day rises), the floor after a stage-2 or
  stage-1 state, rule 3's third sentence and rule 4 in `judge`, the starting policy in `baseline`
  (`sure` False when several sets with the fewest upgrades exist, `sets` counts the sets added).
  `python tools/model_s3.py` runs the hand-worked self-check.
- tools/drive_s3.py (2647527): `python tools/drive_s3.py --src stage-3 --src1 stage-1 --src2 stage-2
  --seed 1 --sequences 24 [--policy unset] [--no-as-of] [--limit 240]`.
- Runs, no difference in any: 30af77d as_of off: baseline seeds 1-6 and 100-123 (stage-1 takeovers),
  default policy seeds 300-323. af90960 (group 3, product code same as 09a7a13) in full with stage-1
  and stage-2 takeovers: baseline seeds 1-24, default policy seeds 500-523. 2880 steps each.
- The driver notices faults planted in the model (../st-work/drive3_sens.py: requirement on an upgraded
  package forgotten, no sets, via cut short, the past one day off): a difference each time.
- Three model readings in DECISIONS.md (past after an own import, several fewest sets, packages of a set).
- tests/stage-3 in full on af90960 (snapshot ../st-work/src3-af90960): 115 run, 115 pass under the
  default policy and under PLAN_POLICY=baseline (outputs ../st-work/s3-all-af90960*.txt).
- Open at 710a7fc, now done: see the next section.

## Stage 3 — reruns on 8366ab3 and 915336e (21 Dec)
- Product code of 8366ab3 and 915336e is the same in stage-1, stage-2 and stage-3 (git diff --stat:
  only stage-3/STATE.md). All runs from snapshots of the commit (git archive), not the working tree.
- tests/stage-2 unchanged against stage-3 at 8366ab3 under PLAN_POLICY=baseline
  (`PLAN_POLICY=baseline python tools/earlier_on_s3.py --tests stage-2 --src <snapshot>/stage-3`):
  127 run, 0 skipped, so the 4 baseline-only tests ran, and all 4 pass. 13 tests fail (16 entries with
  the subtests), the same 13 names as on 30af77d: 12 only on the fields stage 3 adds (`via`,
  `requires`), 1 the restart test that starts its own service; 0 for another reason. No DECISIONS line
  needed: no baseline-only test fails because of the stage-3 text.
- tests/stage-3 on 915336e (snapshot ../st-work/src3-915336e): 115 run, 115 pass under the default
  policy (32.5 s) and 115 pass under PLAN_POLICY=baseline (29.8 s).
- tools/drive_s3.py on 915336e, as_of on, stage-1 and stage-2 takeovers (2 + 2 per run), 16 sequences,
  1920 steps each, no difference in either:
  baseline seeds 700-715: as_of a past day x51, today x16; plans that add a set x30, set left open by
  the text x16; via not its own package x95, two or more in via x95, empty via x1.
  default policy (--policy unset) seeds 900-915: as_of a past day x64, today x17; plans that add a set
  x32; via not its own package x94, two or more in via x93.
  Outputs ../st-work/drive3-915-base-700.txt, drive3-915-unset-900.txt.
- S3-42 rerun on 915336e (snapshot, default policy, tests unchanged; group 3 changed export, import
  and restart after the 30af77d run):
  tests/stage-2 (`python tools/earlier_on_s3.py --tests stage-2 --src <snapshot>/stage-3`): 127 run,
  4 skipped (baseline-only), 13 fail, the same 13 names as on 30af77d: 12 only on `via`/`requires`,
  1 the restart test with its own service, 0 for another reason. All 13 have their S3-42 line.
  tests/stage-1 (`--tests stage-1`): 177 run, 48 fail, the same 48 names as on 30af77d: 47 only on the
  fields stages 2 and 3 add, 1 the restart test, 0 for another reason. With only the stage-2 field
  taken out (`python tools/s1_on_later.py --src <snapshot>/stage-3`): 25 pass, 22 still fail, and those
  22 are exactly the 22 "S3-42 stage-1 test" lines. All 48 have their S2 line; the restart test is
  named in the S3-42 header line. DECISIONS unchanged: 37 S3-42 lines, none missing, none to add.
  Outputs ../st-work/on-s3-t2-915.txt, on-s3-t1-915.txt, on-s3-t1-915-eco.txt.
- tools/judge_w3.py (f11661b, then the final commit): plays a world_3 quarter (job's simulator, imported
  read-only; httpx stubbed when absent) against a service and judges every plan with model_s3's judge.
  `python tools/judge_w3.py --src stage-3 --profile standard|shared|staggered --seed N [--policy ..]
  [--deployments --packages --advisories --days] [--cross] [--limit 240]`. Exit 0 no breach, 1 breach
  or model and service parted or the world stopped the quarter, 3 time limit.
  The model gets every POST the world sends (not the plans, not the reads) and keeps no `as_of` copies.
  Rule 4's "does a set exist" is answered by an exact quick search (mend a broken requirement by moving
  the required package into its range or the requiring one to a newer release); --cross compares it
  with the model's try-every-one search.
  On 915336e, default policy, full quarters, seed 1: standard 90 plans / 4851 upgrades / 2 plans below
  their slots; shared 90 / 4747 / 9; staggered 90 / 4468 / 3. No breach, no search cut off, model and
  service never parted; about 95 s a quarter. Small shared quarter (seed 3, 20 deployments, 30 days)
  with --cross: 30 plans, 758 cross checks, 0 different.
  It reports planted faults (../st-work/judge3_sens.py, in the model only): rule 3 made too strict gives
  13 breaches, rule 4 made too strict 27.
- judge_w3 on bc604da (the Builder's timing-fix slice 2; snapshot ../st-work/src3-bc604da). No breach,
  no search cut off, model and service never parted, every quarter played to its last day.
  Full quarters (90 days, 90 plans each), "below" = plans that take fewer slots than they have, where
  rule 4 is searched:

  | policy   | seed | profile   | upgrades | below | breaches |
  |----------|------|-----------|----------|-------|----------|
  | default  | 2    | standard  | 6154     | 1     | 0        |
  | default  | 2    | shared    | 6525     | 4     | 0        |
  | default  | 2    | staggered | 6181     | 0     | 0        |
  | default  | 3    | standard  | 6141     | 0     | 0        |
  | default  | 3    | shared    | 6311     | 8     | 0        |
  | default  | 3    | staggered | 6329     | 0     | 0        |
  | baseline | 1    | standard  | 3269     | 2     | 0        |
  | baseline | 1    | shared    | 3184     | 10    | 0        |
  | baseline | 1    | staggered | 3335     | 3     | 0        |

  810 plans in all, 28 of them below their slots.
  Small quarters, default policy, seeds 11-15 per profile (`--deployments 20 --packages 14
  --advisories 40 --days 30 --cross`), 30 plans each:

  | profile   | plans | upgrades (seeds 11..15)   | below (11..15)      | breaches | cross checks, different |
  |-----------|-------|---------------------------|---------------------|----------|-------------------------|
  | standard  | 150   | 294, 195, 218, 216, 199   | 24, 28, 30, 29, 30  | 0        | 4062, 0                 |
  | shared    | 150   | 313, 223, 231, 257, 242   | 22, 27, 29, 28, 29  | 0        | 4010, 0                 |
  | staggered | 150   | 312, 221, 235, 239, 237   | 22, 27, 29, 28, 28  | 0        | 3984, 0                 |

  450 plans, 410 of them below their slots; 12056 cross checks of the quick search, 0 different.
  Outputs ../st-work/judge3-bc6-*.txt.
- Loss table on bc604da, the starting figures for the improvement step (taken over from the Builder).
  The Reviewer's tools/loss.py, run with the kickoff Python from the snapshot, own ports 19611-19636:
  `<kickoff>/.venv/Scripts/python.exe tools/loss.py --world 3 --profile P --seeds N --start
  "python -m app" --cwd <snapshot>/stage-3 --port PORT`, PLAN_POLICY unset for the default policy and
  PLAN_POLICY=baseline for the starting policy. Default size, 90 days, the simulator's audit at the end.
  No quarter broke; slowest answer in any quarter 0.297 s (six quarters ran side by side).

  | profile   | seed | loss, default | loss, baseline | default/baseline |
  |-----------|------|---------------|----------------|------------------|
  | standard  | 1    | 212667055     | 226395759      | 0.9394           |
  | standard  | 2    | 171240008     | 188795925      | 0.9070           |
  | standard  | 3    | 115664833     | 152185874      | 0.7600           |
  | shared    | 1    | 319962842     | 323625810      | 0.9887           |
  | shared    | 2    | 294664776     | 317930990      | 0.9268           |
  | shared    | 3    | 201335799     | 249145729      | 0.8081           |
  | staggered | 1    | 314823662     | 316092810      | 0.9960           |
  | staggered | 2    | 288628747     | 302201889      | 0.9551           |
  | staggered | 3    | 198316958     | 229803563      | 0.8630           |
  | standard  | 1-3  | 499571896     | 567377558      | 0.8805           |
  | shared    | 1-3  | 815963417     | 890702529      | 0.9161           |
  | staggered | 1-3  | 801769367     | 848098262      | 0.9454           |
  | all       | 1-3  | 2117304680    | 2306178349     | 0.9181           |

  Outputs ../st-work/loss-bc6-<policy>-<profile>-<seed>.txt and .json.
- Open: nothing of mine. A rerun is owed again if the product code changes after 915336e (the working
  tree held uncommitted changes to stage-3/app/policy_start.py and rule3.py during these runs; they
  are not in the figures).

## Stage 3 — loss breakdown on bc604da (21 Dec)

`tools/loss.py --breakdown [--day-band 15]` (4a833a1; WIP 0c7cb6a) splits one quarter's loss by the
factors of the weight in spec stage-1 §11 and the fields of an exposure: day band, state (the x10
and x5 factors), fix-by term (the severity bands of §9), criticality, days open, ecosystem, and
stage 3's `via`. It stands between the simulator and the service, passes every call on unchanged,
and at the end of each day reads GET /exposures as ops over its own connection. It then carries
out the day's plan itself: an exposure on an upgraded package holds only when the advisory's
ranges contain the upgrade's version (§10); an advisory whose ranges contain it opens one. The
fix-by day is the first day the exposure holds so plus the term of its severity (§9). Nothing of
the simulator is used but the loss it reports: on all four quarters below the parts add up to
exactly that loss.

Two things found on the way, neither a product fault. (1) The scanner reports a plan's upgrades
the day after (§8), so the service's list at the end of a day still holds what that day's plan
closed; the tool removes it. (2) The loss counts fix-by from the day an exposure truly starts to
hold. The service's record follows the scans (rule 1 of §1), so it differs where an upgrade opened
an exposure (recorded a day later) or where a plan closed one and the team's own deploy brought
the package back before the next scan (the record never closed). The row `recorded fix_by
differs` counts those exposure-days; using the recorded fix_by instead puts the total 0.002 % to
0.014 % above the simulator's.

Run, per quarter (PLAN_POLICY unset or `baseline`, own port):
`<kickoff python> tools/loss.py --world 3 --profile standard --seeds 1 --breakdown --start "python -m app"
--cwd ../st-work/src3-bc604da/stage-3 --port 19661 --json <file>`. Seed 1, default size, four
quarters side by side, 85-91 s each. Loss and share of the quarter's loss:

By day:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| days 0- 14 | 3625577 (1.7 %) | 4015125 (1.8 %) | 3773402 (1.2 %) | 4211873 (1.3 %) |
| days 15- 29 | 24247702 (11.4 %) | 25150346 (11.1 %) | 28097179 (8.8 %) | 28235827 (8.7 %) |
| days 30- 44 | 33989008 (16.0 %) | 35900509 (15.9 %) | 47322383 (14.8 %) | 48904011 (15.1 %) |
| days 45- 59 | 41988627 (19.7 %) | 45594639 (20.1 %) | 67297783 (21.0 %) | 68120076 (21.1 %) |
| days 60- 74 | 51346801 (24.1 %) | 54281666 (24.0 %) | 78897538 (24.7 %) | 79305057 (24.5 %) |
| days 75- 89 | 57469340 (27.0 %) | 61453474 (27.1 %) | 94574557 (29.6 %) | 94848966 (29.3 %) |

By state:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| open, x1 | 44221750 (20.8 %) | 52958024 (23.4 %) | 46225142 (14.4 %) | 54322395 (16.8 %) |
| overdue, x5 | 65952405 (31.0 %) | 74514655 (32.9 %) | 68350260 (21.4 %) | 74608485 (23.1 %) |
| exploited, x10 | 15753250 (7.4 %) | 17180380 (7.6 %) | 17069090 (5.3 %) | 18570580 (5.7 %) |
| exploited and overdue, x50 | 86739650 (40.8 %) | 81742700 (36.1 %) | 188318350 (58.9 %) | 176124350 (54.4 %) |

By fix_by:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| severity 0-39, fix within 180 days | 6489335 (3.0 %) | 7031602 (3.1 %) | 6528544 (2.0 %) | 7277154 (2.2 %) |
| severity 40-69, fix within 90 days | 29370317 (13.8 %) | 35275366 (15.6 %) | 29679803 (9.3 %) | 35146277 (10.9 %) |
| severity 70-89, fix within 30 days | 40826865 (19.2 %) | 45177785 (20.0 %) | 68265381 (21.3 %) | 72309392 (22.3 %) |
| severity 90-100, fix within 7 days | 135980538 (63.9 %) | 138911006 (61.4 %) | 215489114 (67.3 %) | 208892987 (64.5 %) |

By criticality:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| criticality 1 | 17226629 (8.1 %) | 18061127 (8.0 %) | 21320501 (6.7 %) | 22609478 (7.0 %) |
| criticality 2 | 33952684 (16.0 %) | 38295454 (16.9 %) | 46773794 (14.6 %) | 50241406 (15.5 %) |
| criticality 3 | 47924802 (22.5 %) | 50070015 (22.1 %) | 73023171 (22.8 %) | 75830088 (23.4 %) |
| criticality 4 | 47933920 (22.5 %) | 52466448 (23.2 %) | 83591596 (26.1 %) | 81340128 (25.1 %) |
| criticality 5 | 65629020 (30.9 %) | 67502715 (29.8 %) | 95253780 (29.8 %) | 93604710 (28.9 %) |

By open since:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| opened that day | 2958378 (1.4 %) | 3170209 (1.4 %) | 3054441 (0.9 %) | 3253152 (1.0 %) |
| 1-7 days | 18197396 (8.6 %) | 21312538 (9.4 %) | 20166803 (6.3 %) | 23128816 (7.1 %) |
| 8-30 days | 84034055 (39.5 %) | 91713445 (40.5 %) | 123068023 (38.5 %) | 125772039 (38.9 %) |
| over 30 days | 107477226 (50.5 %) | 110199567 (48.7 %) | 173673575 (54.3 %) | 171471803 (53.0 %) |

By ecosystem:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| crane | 15014264 (7.1 %) | 21086949 (9.3 %) | 13804485 (4.3 %) | 20813079 (6.4 %) |
| heron | 21562505 (10.1 %) | 34983043 (15.4 %) | 17975729 (5.6 %) | 32470328 (10.0 %) |
| plain | 161154016 (75.8 %) | 153960461 (68.0 %) | 175869992 (55.0 %) | 160040357 (49.5 %) |
| wren | 14936270 (7.0 %) | 16365306 (7.2 %) | 112312636 (35.1 %) | 110302046 (34.1 %) |

By via:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| opened by that day's own upgrade | 175695 (0.1 %) | 242500 (0.1 %) | 180694 (0.1 %) | 256246 (0.1 %) |
| required by another package | 187965765 (88.4 %) | 195763382 (86.5 %) | 296586433 (92.7 %) | 293807910 (90.8 %) |
| top-level package | 24525595 (11.5 %) | 30389877 (13.4 %) | 23195715 (7.2 %) | 29561654 (9.1 %) |

Totals:

| part | standard, default | standard, baseline | shared, default | shared, baseline |
|---|---|---|---|---|
| loss (parts = simulator) | 212667055 | 226395759 | 319962842 | 323625810 |
| recorded fix_by differs, exposure-days | 7442 | 8931 | 7799 | 10275 |
| exposure-days | 346624 | 404481 | 360706 | 415447 |

Read: 86-93 % of the loss sits on packages another package requires; 61-67 % on severity 90+;
the x50 state (exploited and overdue) is 36-41 % on standard and 54-59 % on shared; about half
is on exposures open over 30 days. On shared, wren alone is 34-35 %. Outputs ../st-work/brk3/.

## Stage 3 — rerun on 234c93a, the final commit for the gate (21 Dec)

- 234c93a against bc604da: only stage-3/STATE.md differs; against 915336e the product code differs in
  stage-3/app (planner, policy_common, policy_guard, policy_start, rule3, service). Snapshot
  ../st-work/src3-234c93a (git archive), not the working tree.
- tests/stage-3 (`python tests/stage-3/local.py --src <snapshot>/stage-3`): 115 run, 115 pass under the
  default policy (33.3 s) and 115 pass under PLAN_POLICY=baseline (33.7 s).
- tools/drive_s3.py, as_of on, stage-1 and stage-2 takeovers, 16 sequences, 1920 steps each, no
  difference in either: baseline seeds 1100-1115 (plans compared with the starting policy of stage 3),
  default policy (--policy unset) seeds 1300-1315 (plans compared with rules 3 and 4).
- Outputs ../st-work/s3-all-234c93a.txt, s3-all-234c93a-base.txt, drive3-234-base-1100.txt,
  drive3-234-unset-1300.txt.
- Open: nothing of mine. A rerun is owed again if the product code changes after 234c93a.

## Stage 3 — tools/check_candidate.py (21 Dec)

- `python tools/check_candidate.py --src <stage-3 folder> [--policy unset] [--seeds 1-3] [--parts
  tests,judge,loss] [--jobs 14] [--limit 270] [--python <exe with httpx>] [--keep <folder>]`: one
  candidate through (1) tests/stage-3 under the policy and under baseline, (2) judge_w3 on the three
  profiles at seed 1, (3) tools/loss.py --world 3 on the three profiles over the seeds, total against
  the bc604da figures of bc92c2b (starting policy and that commit's default). One screen, PASS or FAIL
  per part; exit 0 all pass, 1 a part failed, 3 the time limit stopped a run. The loss part fails when
  a quarter broke or the total is above the starting policy's.
- Tried on the 234c93a snapshot, default policy, seeds 1-3: 14 runs side by side in 127 s, PASS on all
  three parts. Tests 115 and 115; judge 90 plans per profile, 2, 9 and 3 below their slots, no breach;
  loss 2117304680 = 0.9181 of the starting policy's, each quarter equal to the bc92c2b figure;
  slowest answer 0.405 s under that load. Screen: ../st-work/cand-234c93a-screen.txt.
- With --limit 25 it ends with exit 3, every part FAIL, and the three services loss.py had started
  are gone (checked by their process numbers).

## Stage 3 — traps for the improvement step's ways (21 Dec)

Asked by the Lead: for each way of the Builder's plan (NOTES-builder.md, last section), the
sentences it could break and a small case a careless version breaks. Twelve tests in
tests/stage-3/test_06_ways.py (df7a99e), every expected plan forced by rules 3 and 4 alone, so
they hold under any policy; 12/12 on 234c93a under the default policy and under baseline.

| way | sentence it could break | the careless version | the case (test) |
|---|---|---|---|
| fit | rule 3, third sentence | asks rule 3 about each upgrade against the fleet, not against the plan's other upgrades of that deployment | api 2.0.0 (requires libz below 1.1.0) and libz 1.1.0 are each allowed alone, never together (Fit.test_two_upgrades_each_allowed_alone_but_not_together) |
| fit, wager | rule 3, third sentence | takes the newest release | libz 2.0.0 and 3.0.0 break api's requirement, 1.1.0 and 1.2.0 do not (Fit.test_the_newest_release_is_not_always_allowed) |
| bundle, rides | rule 3, third sentence; "only deployments whose windows include the plan's day"; "On a day it is frozen, a plan has no upgrade of it" | copies a set's versions to every deployment that runs the package | d2 runs tool 1.0.0 requiring libz below 1.1.0, d3 runs api without libz; d2 outside its windows; d2 frozen (Bundle, three tests) |
| bundle | rule 3; rule 4 | leaves part of a set when a single upgrade took a slot | plain, three and four slots, the set of d1 beside libz on d2 (Bundle.test_no_part_of_a_set_beside_a_single_upgrade) |
| bridge | rule 3, third sentence; "With two slots no set fits, and the exposure may stay open" | moves a part of the set that is allowed only with the rest | with api 1.5.0 and worker 1.5.0 (libz below 2.0.0) released, two slots may move only those; three slots must close; after the bridge one slot closes (Bridge, three tests) |
| whole | rule 4 | holds a single upgrade back for a heavier set that does not fit the slots | libz 1.1.0 alone closes L1; api 2.0.0 with libz 2.0.0 closes both and takes two slots; one slot must give libz 1.1.0 (Whole, two tests) |
| guard, rides | rule 4 | keeps a slot back, or leaves a deployment out, while a set can be added | the example on d1, d2, d3: four slots or more must hold all three sets, three slots whole sets only (Guard) |

What a plain test cannot reach (a careless way that breaks a rule only on a large fleet) goes
to the judge: tools/check_candidate.py part 2b plays twelve small quarters (8 deployments, 10
packages, 40 advisories, 30 days with --cross at seeds 1-3; 20 deployments, 20 packages, 80
advisories, 45 days at seed 1; each profile). On 234c93a: 405 plans, 355 of them below their
slots, so rule 4 is searched on nearly every plan (a full quarter: 2, 9 and 3 of 90), no
breach. `--parts tests,judge` on 234c93a: 17 runs in 92 s, PASS; tests 127 and 127.

One reading the traps rest on, as the judge and the model have had it since group 2: a set
"added to the plan" holds no package the plan already moves, and it must fit the slots that
are left. So a single upgrade in the plan can lawfully shut out a set (Whole, two slots: both
plans accepted).

## Stage 3 — recheck of e5cd156, the final improved version (21 Dec)

- Report: reviews/stage-3-recheck-e5cd156.md. Frozen copy ../st-work/src3-e5cd156, --jobs 6, one heavy
  run at a time, tasklist checked before. All parts PASS under both policies; 9 default quarters to day
  90 under the judge, 810 plans, 0 breaches; loss 893517052 = 0.3874 of baseline 2306178349 (standard
  0.4895, shared 0.3660, staggered 0.3417); seed 1 twice: spread 0.049 / 0.307 / 0.336 %; drive_s3
  0 differences (unset seeds 1700-1715, baseline 1500-1515). Slowest answer 0.363 s.
- Open: nothing. Not done: plan-by-plan comparison of the two seed-1 runs.

## Stage 4 (21 Dec)

State: RULES.md rows S4-01..S4-43 committed (a5facf3 WIP, then the checked version). Values
derived twice from spec/stage-4.md; second pass changed only the plan rows (S4-34..37 now
release only libz 1.0.0 and 1.1.0 so one upgrade is lawful).
HR: 06 10 14 18 19 21 22 26 32 38 40 42. PB: 10 18 19 21 22 26 32 40.
Readings R4-a..R4-g are under the table; none ruled by the Lead yet.
Timeline V (in RULES.md) is the shared fixture for S4-20, 22, 23, 25, 26, 27, 40, 41, 42.

Next slices, in order (each: write, run nothing against product code I have read, commit, note):
1. tests/stage-4/api.py + local.py (copy the stage-3 runner pattern, own port, fresh data dir)
   + test_01 amendments/withdrawal (S4-01..11).
2. test_02 since (12-15) + test_03 moments and late scans (16-24).
3. test_04 known (25-27) + test_05 acceptances (28-33).
4. test_06 plans/failed upgrades (34-36) + test_07 import (37-39), restart, export, parallel (40-42).
5. make_plan.py -> TEST_PLAN.md; S4-43 run of tests/stage-1..3 against stage-4, DECISIONS lines.
Then model_s4 / drive_s4 when the Lead sends it.
stage-4/ product code: not read. Builder has uncommitted work there (amend.py etc.), not mine.

State 21 Dec, after slice 5a (bcf470b): tests/stage-4 is complete for S4-01..S4-42, 56 tests:
test_01 amendments (11), test_02 since (4), test_03 moments and late scans (9), test_04 known
(4), test_05 acceptances (6), test_06 plans (7), test_07 import (6), test_08 restart, export,
parallel (9). own.py holds the own-service, transfer and parallel helpers. Every slice was
dry-run on the finished stage-3 service: assertion failures only, no errors.
Commits: c28cb03, 9a36502, de8077d, d42f3d4, 8db279b, d05e14d, bcf470b.
Readings R4-a..g: all ruled by the Lead (DECISIONS.md lines 232-238).
No size-limit test: the job text has no request-body limit (stage 1, Resource limits).
Run: python tests/stage-4/local.py --src stage-4   (again with PLAN_POLICY=baseline).
Open: S4-43. tools/earlier_on_s4.py is written and compiled, not yet run; run it for stage-3,
stage-2 and stage-1 once the Builder's stage 4 is complete, then one DECISIONS.md line per
failing earlier test with the sentence of the job text. Expected kinds: `amended_day` and
`withdrawn_day` on an advisory, `accepted_until` on an exposure, a scan up to 14 days late
now accepted. Then model_s4 / drive_s4 when the Lead sends it.

### Stage 4: reference model and driver (21 Dec, Lead's message 32804af3)

- tests/stage-4 is 60 tests (last tests commit 0fb5af1, test_09: what lands between a late scan's day and now; a flag refused twice).
- tools/model_s4.py (cf3895e, takeover 30fbed0): Model(model_s3.Model). Keeps `fleet` (what ran at the start), `log` of accepted
  lines (number of acceptance, day, kind, what it carried), `accepts`, `start` (highest day of an imported stage-3 document),
  `old_advisories`, `old_opened`. `view(as_of, cut)` walks the log by day (a late scan after everything already accepted with its
  day or lower, R4-f) and keeps only lines accepted up to `cut` when `known` is given. from_stage_3/2/1 take a model over.
  `python tools/model_s4.py` works the examples of the text by hand (prints three "self-check ok" lines).
- tools/drive_s4.py (f5ea3b0, takeovers 4f96756, accept_twice 553c0f1, before() 1b4337b): Run/Maker over drive_s3. New steps:
  amend, withdraw, accept, accept_twice, plans_twice, restate (a chain around one exposure), before (reads below an imported
  document's day), late scans (1..14 back, 15 and more for the refusal), flags with since, known on 60 % of as_of reads.
  Every third sequence (or --takeover-every N) begins on a stage-1/2/3 service and its export is imported.
- tools/wrong_models_s4.py: the model made wrong one rule at a time, 12 rules; all 12 are caught by the driver's sequences
  (two were not at first: the lowest `until` of two acceptances, and `known` below an imported document's day; the driver got
  accept_twice and before() for them).
- Runs against stage-4 (last stage-4 commit 5b3c24d), own free port, fresh data folder, outputs in ../st-work/s4-drive-N.txt:
  | run | policy | takeovers | seeds | steps | differences |
  |---|---|---|---|---|---|
  | 1 | baseline | no | 1-8 | 960 | 0 |
  | 2 | baseline | no | 9-68 | 7200 | 0 |
  | 3 | unset | no | 101-140 | 4800 | 0 |
  | 4 | baseline | every 3rd | 1-12 | 1440 | 0 |
  | 5 | baseline | every 2nd | 201-260 | 7200 | 0 |
  | 6 | unset | every 3rd | 301-350 | 6000 | 0 |
  | 7 (driver at 1b4337b) | baseline | every 3rd | 401-450 | 6000 | 0 |
  | 8 (driver at 1b4337b) | unset | every 2nd | 501-550 | 6000 | 0 |
  330 sequences, 39 600 steps, no difference. The same driver on the stage-3 service differs at step 3 (no amended_day).
- Open: S4-43 (earlier tests on stage-4, tools/earlier_on_s4.py) waits for the Lead's word that the build is complete.

### Stage 4: S4-43 and the Reviewer's P-f, P-g (21 Dec, Lead's messages 3552d9e7 and cc0cab9d)

- stage-4 at 7c02c5f taken with `git archive` into ../st-work/s4-at-7c02c5f (outside the repo; the working folder holds the
  Builder's improvement step). `python tools/earlier_on_s4.py --tests stage-N --src ../st-work/s4-at-7c02c5f/stage-4`:
  stage-1 49/177 fail, stage-2 13/127, stage-3 16/127; the same under PLAN_POLICY=baseline for stage-2 and stage-3.
  Outputs ../st-work/s4-43-stageN.txt. Four kinds, DECISIONS.md "S4-43" lines (ea484f7); none unexplained.
  Against stage-3 the stage-1 tests failed 48 and the stage-2 tests 13: stage 4 adds one failing test
  (stage-1 CheckOrder.test_stale_time_before_the_state, a scan six days late).
- tests/stage-4/test_10_acceptance_edges.py (6077772), 62 tests: an acceptance of the opening day alone; four acceptances
  at once with the closing scans of their day. Both pass on 7c02c5f under both policies.
- Open: the Lead will tag me to rerun drive_s4 with the same seeds on the Builder's improvement commit.

### Stage 4: driver on the Builder's improvement commit 110acdd (21 Dec, Lead's message a2016015)

- stage-4 at 110acdd taken with `git archive` into ../st-work/s4-at-110acdd; driver at 1b4337b, model at 30fbed0; own free
  port, fresh data folder; outputs ../st-work/s4-110acdd-N.txt. All seven seed ranges of the earlier runs:
  330 sequences, 39 600 steps, no difference.
  | run | policy | takeovers | seeds | steps | differences |
  |---|---|---|---|---|---|
  | 7 | baseline | every 3rd | 401-450 | 6000 | 0 |
  | 8 | unset | every 2nd | 501-550 | 6000 | 0 |
  | 1+2 | baseline | no | 1-68 | 8160 | 0 |
  | 3 | unset | no | 101-140 | 4800 | 0 |
  | 5 | baseline | every 2nd | 201-260 | 7200 | 0 |
  | 6 | unset | every 3rd | 301-350 | 6000 | 0 |
  | 4 | baseline | every 3rd | 1-12 | 1440 | 0 |

### Stage 4: driver on the Builder's final improvement commit e0effbc (21 Dec, Lead's message 6d67c797)

- stage-4 at e0effbc (default policy `sharp`) taken with `git archive` into ../st-work/s4-at-e0effbc; driver at 1b4337b,
  model at 30fbed0; own free port, fresh data folder each run; outputs ../st-work/s4-e0effbc-N.txt.
  All seven runs of 883dcdf, the same seeds and step counts: 330 sequences, 39,600 steps, 0 differences
  (06:00 to 06:16 UTC). Runs 5 and 4 ran side by side by my slip, the others one at a time; the Reviewer's
  measurement of the same commit (tools/loss.py) was running on the machine at the end of my runs.
  | run | policy | takeovers | seeds | steps | differences |
  |---|---|---|---|---|---|
  | 8 | unset | every 2nd | 501-550 | 6000 | 0 |
  | 6 | unset | every 3rd | 301-350 | 6000 | 0 |
  | 3 | unset | no | 101-140 | 4800 | 0 |
  | 7 | baseline | every 3rd | 401-450 | 6000 | 0 |
  | 5 | baseline | every 2nd | 201-260 | 7200 | 0 |
  | 4 | baseline | every 3rd | 1-12 | 1440 | 0 |
  | 1+2 | baseline | no | 1-68 | 8160 | 0 |
