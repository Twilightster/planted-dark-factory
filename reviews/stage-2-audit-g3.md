# Reviewer early audit: stage 2, group 3 (Dashboard, stage-1 import) on ad7e5f9

## (a) Dashboard: tools/dash_check.py --setup at 1280 and 390 px
**Result: 70 checks, 0 failed** (`reviews/stage-2-raw/audit-g3/dash-ad7e5f9.out`).

**How it was run:**
- Fresh clone at ad7e5f9 (`%TEMP%\rev-c10-s2-g3-ad7e5f9`).
- `run_dash.py` started `stage-2/` from source on port 18471 with a fresh DATA_DIR, through Popen. It ran the tool with the kickoff venv's Playwright Chromium, then stopped the service by PID. Port 18471 was free afterwards.
- The tool reset the service and built 72 exposures in four ecosystems, 60 of them heron.

**Pictures:** `reviews/stage-2-raw/audit-g3/shots-ad7e5f9/`. There are five states at each width:
- `1280-1-before-open.png`, `1280-2-wrong-token.png`, `1280-3-open.png`, `1280-4-filter-heron.png`, `1280-5-after-refresh.png`
- the same five names with `390-` in front.

**Measured:**

| | 1280 px | 390 px |
|---|---|---|
| Sideways scroll (scrollWidth = clientWidth) | none, every state | none, every state |
| Page height, open | 2587 | 4094 (1.6× the wide page) |
| Worst text contrast | 5.59:1 | 5.59:1 |
| Token input | labelled; focus shows a solid 3px outline | labelled; focus shows a solid 3px outline |

**Looked at as a whole (1280-3-open and 390-3-open):**
- Wide: a heading, a token card, five summary cards, then a table with named columns (Deployment, Advisory, Package, Version, Fix by day, State) and a coloured state badge. Under the table, a line says these are the first 50 and that there are more.
- Narrow: the same content as stacked cards. Fix-by is labelled "due day"; the advisory and version show without labels. This is noted, not failed: every value is on the page and the wide view names the columns.
- Neither screen looks unfinished or unbalanced.
- The 390 pass shows day 11, because the 1280 pass marked H1 exploited at day 11 before its refresh. The tool compared every value with the API at the moment it read it.

## (b) The stage-1 import
**Result: 37 checks, 0 failed** (`reviews/stage-2-raw/audit-g3/import-ad7e5f9.out`; probe `import_probe.py`).

**Sentences tested:**
- spec/stage-2.md "Upgrades": "`POST /_test/import` also accepts a document exported by the stage-1 service. Every package in it is in `plain`, and the quarter continues from where the export left it. A response completed before the export is repeated exactly as it was."
- stage-1 §13: "An import of a document the service did not produce is `422 validation_failed` and changes nothing."

**How it was run:**
- stage-1 came from `git archive fc05056 stage-1` and ran from source on port 18472.
- stage-2 at ad7e5f9 ran on port 18471.
- Every start was through Popen with a fresh DATA_DIR, and every stop was by PID. 5 starts and 5 stops; both ports were free afterwards.

**The stage-1 quarter:** 13 keyed calls on stage-1, and every answer was kept:
- 3 releases;
- 1 duplicate release (409 already_released);
- 2 scans;
- advisory A1, then A1 marked exploited;
- a change;
- a plan for day 3;
- a second plan for day 3 (409 already_planned);
- a new token for t1 on day 4;
- a stale release (409 stale_time).

Then `GET /_test/export`.

| Check | Expected | Observed |
|---|---|---|
| I0 / I1 stage-1 export; stage-2 import | 200 / 204 | 200 / 204 |
| I2 `GET /deployments/d1`, `/deployments/d2`, `/exposures` and `/advisories/A1` on stage-2 | every package record has `"ecosystem": "plain"`; with that field removed, each equals the stage-1 read | as expected (8 checks) |
| I2 `GET /summary` | equals the stage-1 read | equal |
| I3 every one of the 13 stage-1 keys repeated on stage-2 with its body | status and body exactly as stage-1 answered, **without `ecosystem`**, refusals included | 13 of 13 exact. For example, plan p1 repeats `{"deployment_id":"d1","package":"libz","version":"1.3.0"}` |
| I4 a stage-1 key with another body | 409 idempotency_key_reuse | as expected |
| I5 / I11 a release and a plan dated day 3 (the imported highest day is 4) | 409 stale_time | as expected |
| I6 the token change from stage-1 | old T1 → 401; T1b → 200 | as expected |
| I7 / I8 release plain libz 1.2.0 / heron libz 1.2.0 | 409 already_released (the imported release is plain) / 201 | as expected |
| I9 a plan for day 4 with slots=1 | the only allowed upgrade: d2 → plain libz 1.3.0 (d1 is out of its window on day 4) | `[{"deployment_id":"d2","ecosystem":"plain","package":"libz","version":"1.3.0"}]` |
| I10 a second plan for day 4 | 409 already_planned | as expected |
| I12 after a restart | all 13 stage-1 keys still repeat exactly | 13 of 13 |
| I13 stage-2 export of the imported state, imported into another fresh stage-2 | 204, and all 13 keys repeat exactly | as expected |
| I14 a tampered stage-1 document: not an object / an unknown top-level field / a top-level field removed | 422 validation_failed, and the export before equals the export after | 422 ×3, nothing changed |

## (c) Dry run of S2-33 and S2-27b (planted on ad7e5f9, suite frozen at bae31f7)
**Result: 2 of 2 caught, under both PLAN_POLICY unset and baseline.**

**How it was run:**
- Suite: `git archive bae31f7 tests` into `%TEMP%\rev-c10-tests-bae31f7`. It holds test_01 to test_05, 124 tests.
- Bugged copy: a scratch clone at ad7e5f9 (`%TEMP%\rev-c10-s2-pbdry-ad7e5f9`). Each patch was applied there, then `python tests/stage-2/local.py --src <clone>/stage-2` was run, then the folder was restored with `git checkout -- stage-2`. 0 files were dirty after each restore.
- STAGE1_SRC was set to the clone's `stage-1/`, which is unchanged from fc05056 (`git diff fc05056 ad7e5f9 -- stage-1` is empty).
- Patches: `reviews/stage-2-pb/S2-33.patch` and `S2-27b.patch`, built by `make_patches_g3.py`.
- Raw output: `reviews/stage-2-pb/raw-g3/`.
- Nothing was committed to `stage-2/`.

**Control runs:**
- unset: Ran 124, OK (skipped=4).
- baseline: Ran 124, OK.
- An earlier unset control without STAGE1_SRC failed the 3 FromStage1 tests. That was a fault in how I set up the run: the archive has no `stage-1/` folder beside the tests. Its output is kept as `control-unset-run1-no-stage1-src.txt`.

| Bug | Planted slip (one line) | unset | baseline | Caught by (test_04_restart_transfer_parallel) |
|---|---|---|---|---|
| S2-33 stage-1 key records dropped | `transfer.py` `from_stage_1`: `new["idem"] = []` | FAILED (failures=2) | FAILED (failures=2) | FromStage1.test_a_stage_1_export_is_accepted, FromStage1.test_a_stage_1_export_twice_and_on |
| S2-27b a yank lost on restart | `state.py` `replay`: a journalled op is applied only if it is not a yank. The key record is still replayed | FAILED (failures=2) | FAILED (failures=2) | Restart.test_every_stage_2_record_survives_a_hard_kill (S2-45), Restart.test_yanks_and_freezes_answered_before_a_kill_in_the_middle |

This closes the S2-27 gap noted in stage-2-audit-g2.md. The Spec Tester named the same two tests for it (3b42ab5).

## Summary
- (a) Dashboard: 70 checks, 0 failed.
- (b) Stage-1 import: 37 checks, 0 failed.
- (c) Planted bugs: 2 of 2 caught, under both policies.
- No failures for the Builder and no gaps for the Spec Tester.
