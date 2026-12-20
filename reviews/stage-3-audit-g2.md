# Reviewer early audit, stage 3 group 2 ("Plans", "A starting policy") on 0ef0039 — PASS, 1 missing test

**Setup**
- Frozen clone at 0ef0039: `%TEMP%\rev-c10-g2-s3-0ef0039`. The service ran from `stage-3/` source on my own ports, 18482–18488, with a fresh data folder each time. Each service was stopped by its own PID.
- 533eae6 is an ancestor of 0ef0039, and `git diff 533eae6 0ef0039 -- tests` is empty, so the clone's tests are the tests at 533eae6.
- Raw output is in `reviews/stage-3-raw/audit-g2/`. Slices were committed as 96ece5a, eedacc6 and f4c7ceb.

## 1. tests/stage-3 at 533eae6 against 0ef0039
| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 75 tests in 10.0 s, **OK** | `tests-s3-default.txt` |
| PLAN_POLICY=baseline | Ran 75 tests in 9.8 s, **OK** | `tests-s3-baseline.txt` |

- The two runs happened at the same time, each on its own port. Both passed.
- test_03 names S3-19 to S3-27, all nine rows.

## 2. world_3 seed 1, default policy: every plan judged by `tools/plan_check_s3.py`
`plans_w3.py` plays the quarter with `tools/loss.py`'s `play`. After each 201 `POST /plans`, it takes `GET /_test/export` outside the simulator's timing and judges the plan against it. A plan changes no fleet state, so the export is the fleet the plan saw.

| Profile | Days played | Plans | Lawful | Fewer than `slots` (rule 4 searched) | Deployment-days with 2+ upgrades together | Upgrades |
|---|---|---|---|---|---|---|
| standard | 90 of 90 | 90 | **90** | 2 | 1,164 | 4,851 |
| shared | 90 of 90 | 90 | **90** | 9 | 1,190 | 4,747 |
| staggered | 90 of 90 | 90 | **90** | 3 | 1,108 | 4,468 |

- In total, 270 of 270 plans are lawful by rule 3 (s1–s3) and rule 4. The simulator also raised no fault during the 90 days of play.
- Each run stopped afterwards, at the audit's first `as_of` read ("as of day 0: exposures differ"). That is group 3, which is not in yet.
- Slowest answers during play: 0.145 / 0.142 / 0.121 s.
- Raw: `plans-w3-<profile>.txt`, `.jsonl` (each plan with its verdict) and `plans-w3-summary.txt`.

## 3. Audit probes on my list items (`s3_g2_probe.py`; `probe-default.txt` 18 PASS, `probe-baseline.txt` 18 PASS, FAILED 0 each)
- Every plan below was also judged LAWFUL by the checker on the service's export.
- "exact" means the only lawful plan (Lead reading 4), asserted under both policies. "baseline" means the plan the starting policy fixes, asserted under baseline only.

| Item | Sentence | Case | Default | Baseline |
|---|---|---|---|---|
| C13, C12 | rule 4, and the example paragraph; "carried out at the same time" | The example with 5 and 3 slots gives exactly the triple (api 2.0.0, worker 2.0.0, libz 1.1.0). With 2, 1 and 0 slots it gives `[]` | PASS | PASS |
| C11 | rule 3 s3: "Moving to the also released libz 2.0.0 would break the worker's requirement" | libz 2.0.0 never appears in any plan (all 18 cases, and the world runs by checker). With libz 1.1.0 yanked, 3 slots give `[]` | PASS | PASS |
| C11 | rule 3 s3, Lead reading 1 | libz 1.1.0 requires ghost, which is not run, so 1 slot gives exactly libz 1.2.0 | PASS | PASS |
| C11 | stage-2 freezes, carried | The example frozen on day 1 gives `[]`. Day 2 gives the triple | PASS | PASS |
| C14 | stage-2 "Plans" slots, with rule 4 | Two deployments with the example: 6 slots give exactly both triples. 3 slots give both triples, since the wren slots are shared (baseline exact). 2 slots give `[]` | PASS | PASS |
| C25 | "add such a set with the fewest upgrades" | A 2-set {api 2.0.0, libz 1.1.0} against a 3-set {api, worker, libz 2.0.0}: 2 slots give exactly the 2-set. With 5 slots baseline gives the 2-set | PASS | PASS |
| C25 | "When a walk adds an upgrade, walk the list again", and the set step | d1 has the example (crit 3); d2 has a plain zz single (crit 1). 3 slots give {zz} only, since the set no longer fits. 4 slots give exactly the triple + zz | PASS | PASS |
| C25 | "add such a set … and walk again" | tool 2.0.0 requires libz ≥ 1.1.0, so it fits only once the set is in. Baseline gives the triple + tool 2.0.0 at 4 slots and the triple at 3 | PASS | PASS |

Not checked in this early audit:
- Restart and size limit. Group 2 adds no new kind of record, and both were PASS at group 1.
- The Spec Tester's driver against a reference model on my own seeds. That comes at the full audit.

## 4. Missing test, for the Spec Tester
**Baseline: walk again after a set.** The sentence is "add such a set with the fewest upgrades and walk again". At 533eae6, no test has a single upgrade that becomes allowed only after a set is added:
- test_03 line 159 walks again after a single upgrade;
- lines 208–236 add a single before a set.

A baseline that stopped after adding a set would pass every current test. My probe catches it: with 4 slots it expects the triple + tool 2.0.0. 0ef0039 gets it right.

## 5. Notes
- Source size: the largest files are `policy_common.py` with 284 lines, `state.py` with 251 and `policy_group.py` with 181. None is over about 300.
- Nothing goes to the Builder.

## Result
**Group 2 PASS on 0ef0039:**
- 75 of 75 tests under each policy;
- 270 of 270 world_3 plans lawful by the independent checker;
- 18 of 18 probes under each policy.

One missing test goes to the Spec Tester: a baseline single upgrade that fits only after a set.
