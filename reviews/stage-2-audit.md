# Reviewer step 2: rule audit, stage 2, on commit bb5ff0d (stage-2/ as at 31085ad)

**Frozen clone:** `%TEMP%\rev-c10-audit-s2-bb5ff0d`, HEAD bb5ff0d. Its `stage-2/` tree is 7c1893c, the same tree the gate passed (1171fe9). The Builder's improvement work in the shared folder does not touch this clone.
Raw output: `reviews/stage-2-raw/audit/`.

## Slice 1: what changed since the early audits, coverage of every row, the two new tests

### 1.1 What changed since g1, g2 and g3
- **g1** (Ecosystems, Versions) ran on 78f6e2a. **g2** (Plans, Yanks, Freezes, starting policy) ran on a8183c6. **g3** (Dashboard, stage-1 import) ran on ad7e5f9.
- `git diff --stat ad7e5f9 31085ad -- stage-2`: only `httpd.py` (+47), `policy_ahead.py` (+29), `policy_common.py` (+3) and `__main__.py` (+3) changed in `app/`, plus docs and two unit tests. This is the answer-time work (61a49fd, 31085ad).
  - `__main__.py` sets `sys.setswitchinterval` (SWITCH_INTERVAL, default 0.0005). `httpd.py` hands connections to waiting threads (WORKERS). Neither changes what an answer says.
  - `policy_ahead.py` keeps each pair's value per (package, running version, open exposures, horizon, left), worked out at criticality 1 and multiplied by the pair's criticality. I read `value_over`: it uses only `pair.open`, `pair.crit`, `left` and the span, so the key holds everything the value depends on. The plan stays the same plan. This touches only how the `ahead` policy scores; plan rules 1–4 are checked by the tests and the driver below.
- Tests changed since the gate only in dabe00d: `test_01_ecosystems.py` (+13) and `test_04_restart_transfer_parallel.py` (+39). Also `tools/drive_s2.py` (+14/-6) changed.
- So the g1–g3 findings (0 failures) stand for everything except the answer-time code. That code is covered again by the full suite runs here and by the HR checks and the driver in the next slices.

### 1.2 Team suite on the frozen clone, both policies
| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 127 tests in 78.349s, OK (skipped=4, the baseline-only tests) | `team-default.txt` |
| PLAN_POLICY=baseline | Ran 127 tests in 63.413s, OK | `team-baseline.txt` |

127 = the gate's 125 plus the two dabe00d tests.

### 1.3 The two new tests from dabe00d, run by name
I ran them verbosely against `stage-2/` started from source on port 18471, with a fresh data folder, once per policy (`new-tests-default.txt`, `new-tests-baseline.txt`):
- `test_01_ecosystems.ExposureFilter.test_a_bad_value_beside_another_bad_parameter_is_422` (S2-05, S1-53, S1-54): ok in both policies.
- `test_04_restart_transfer_parallel.Parallel.test_two_writings_of_one_version_at_once` (S2-48 HR, S2-08, S2-43): ok in both policies.

### 1.4 Coverage: every row S2-01..S2-49 against tests/stage-2
- Method: count the times each row id appears in a test of the frozen `tests/stage-2/`.
- **48 of 49 rows** are named by at least one test.
- **S2-49** ("The stage-1 requirements continue to apply, with the changes below") has no unittest. `make_plan.py` lists it under ELSEWHERE as `tools/s1_on_later.py`. The gate ran that tool: of the 48 straight failures, 47 differ only by `ecosystem`, the remaining one is the own-service restart test with the same difference, and 0 fail for another reason. I count it as covered by that tool. No missing test.
- Spec Tester example against Builder behaviour: every test that names a row encodes the Spec Tester's example for it. All 127 pass in both policies, so the Builder's service gives the example's answer on every row. The Lead's rulings in RULES.md (the group 1–3 comparisons) are what the tests check where the two examples differed.
- **Source file size:** the largest file in `stage-2/app` is `policy_common.py` at 278 lines (`wc -l`). None is over about 300.

| row | rule (spec sentence, cut) | tests naming it (count) |
|---|---|---|
| S2-01  | Ecosystems "A package is its ecosystem and its name together: `libz` in `wren` and `libz` in `crane` are two packages, each with its own releases a... | test_01_ecosystems (4) |
| S2-02  | Ecosystems "A release, an advisory and each entry of a scan's `packages` may carry `\"ecosystem\"`. Without it, the package is in `plain`. Any othe... | test_01_ecosystems (6) |
| S2-03  | Ecosystems "Every record that names a package carries its ecosystem beside it" (the five records shown) | test_01_ecosystems (2) |
| S2-04  | Ecosystems "A deployment's `packages` are in order of ecosystem name, then package name, each compared as a string (§3)." | test_01_ecosystems (1) |
| S2-05  | Ecosystems "`GET /exposures` takes one more optional query parameter, `ecosystem`: only the exposures of packages in that ecosystem. Any other valu... | test_01_ecosystems (4) |
| S2-06  | Versions "Where a version is expected (a release, a range, a scan), text that is not a version of the package's ecosystem ... is `422 validation_fa... | test_02_versions (5) |
| S2-07  | Versions "or is longer than 64 characters, is `422 validation_failed`" | test_02_versions (5) |
| S2-08 **HR PB** | Versions "Two versions are **the same version** when neither is older than the other, even when they are written differently. ... every rule about ... | test_02_versions (5), test_04_restart_transfer_parallel (2) |
| S2-09  | Versions "Records keep a version as the request that gave it wrote it: a release as released, ranges as published, a deployment's `packages` and an... | test_02_versions (4) |
| S2-10  | Versions "a **number** is a non-negative integer written in decimal with at most 9 digits and no leading zero (`0` itself is allowed)" | test_02_versions (4) |
| S2-11  | plain "As §3: `MAJOR.MINOR.PATCH`, three numbers separated by dots, compared component by component." | test_02_versions (3) |
| S2-12  | wren grammar "`MAJOR.MINOR.PATCH`, optionally followed by `-` and a pre-release, optionally followed by `+` and build metadata"; identifiers "one o... | test_02_versions (1) |
| S2-13  | wren order 1 and 2 "`MAJOR.MINOR.PATCH`, as in `plain`. A version without a pre-release is newer than one with a pre-release." | test_02_versions (2) |
| S2-14 **HR PB** | wren order 3 "two numeric identifiers as numbers, two alphanumeric identifiers as strings, and a numeric identifier is newer than an alphanumeric o... | test_02_versions (7) |
| S2-15  | wren order 4 "Build metadata is ignored." | test_02_versions (1) |
| S2-16  | heron grammar "An optional epoch and `!`, then a release, then at most one suffix"; "The release is one to five numbers separated by dots"; suffix ... | test_02_versions (1) |
| S2-17 **HR** | heron order 1 and 2 "The epoch, as a number. The release, component by component as numbers, the shorter one taken as followed by zeros." | test_02_versions (3) |
| S2-18 **HR PB** | heron order 3 and 4 "`.dev` is older than `a`, which is older than `b`, then `rc`, then no suffix, then `.post`. Two suffixes of the same kind, by ... | test_02_versions (6) |
| S2-19  | crane grammar "An optional epoch and `:`, then an upstream part, then optionally `-` and a revision"; "The upstream part starts with a digit. ... e... | test_02_versions (1) |
| S2-20 **HR** | crane order "by the epoch, as a number, then the upstream parts, then the revisions"; "A version without a revision has revision `0`"; "Two digit r... | test_02_versions (3) |
| S2-21 **HR PB** | crane order "Two non-digit runs compare character by character. In this order, `~` is older than the end of a run, which is older than any letter; ... | test_02_versions (5) |
| S2-22 **HR PB** | Plans "the upgrades of one `wren`, `heron` or `crane` package to the same version take one slot together, on however many deployments. Each upgrade... | test_03_plans_yanks_freezes (6) |
| S2-23  | Plans rule 4 "A plan's upgrades take fewer than `slots` slots only when no further upgrade allowed by 3 would close an open exposure." | test_03_plans_yanks_freezes (2) |
| S2-24  | Yanks "`POST /yanks` feed" ... "`ecosystem` is optional, as for a release; `version` names a released version, and the answer names that release as... | test_03_plans_yanks_freezes (4) |
| S2-25  | Yanks "A version that has not been released is `409 unknown_release`; a release already yanked is `409 already_yanked`." | test_03_plans_yanks_freezes (3), test_04_restart_transfer_parallel (1) |
| S2-26  | Yanks "A yank takes an `Idempotency-Key` as in §12." | test_03_plans_yanks_freezes (3), test_04_restart_transfer_parallel (1) |
| S2-27 **HR PB** | Yanks "From the yank on, no plan upgrades to the yanked release: rule 3 of §1 allows only released versions that are not yanked. A scan may still r... | test_03_plans_yanks_freezes (4) |
| S2-28  | Freezes "`POST /freezes` team (own deployments), ops" → 201 | test_03_plans_yanks_freezes (3) |
| S2-29  | Freezes "`from` is a day, at least `day`; `until` is a day, at least `from`." | test_03_plans_yanks_freezes (3) |
| S2-30  | Freezes "An unknown deployment, or another team's to a team, is `404 not_found`." | test_03_plans_yanks_freezes (3) |
| S2-31  | Freezes "A freeze takes an `Idempotency-Key` as in §12." | test_03_plans_yanks_freezes (4), test_04_restart_transfer_parallel (1) |
| S2-32 **HR PB** | Freezes "A deployment is frozen on every day from `from` to `until` of each of its freezes. On a day it is frozen, a plan has no upgrade of it, wha... | test_03_plans_yanks_freezes (5) |
| S2-33 **HR PB** | Upgrades "`POST /_test/import` also accepts a document exported by the stage-1 service. Every package in it is in `plain`, and the quarter continue... | test_04_restart_transfer_parallel (5) |
| S2-34  | Dashboard "`GET /dashboard` serves a page for the operations team and needs no token. It is served by the service itself and loads nothing from any... | test_05_dashboard (2) |
| S2-35  | Dashboard table: `dashboard-token` "Text input for the ops token"; `dashboard-open` "Button. Reads the fleet with the token in `dashboard-token` an... | test_05_dashboard (2) |
| S2-36  | Dashboard `dashboard-error` "Visible, with a message, when the token is not the ops token. No part of the fleet is shown with it. Absent or hidden ... | test_05_dashboard (1) |
| S2-37  | Dashboard "`summary-day`, `summary-open-exposures`, `summary-overdue`, `summary-exploited-open`, `summary-risk`: The five fields of `GET /summary`,... | test_05_dashboard (2) |
| S2-38  | Dashboard `exposures-ecosystem` "`select` with five options, whose values are the empty string (every ecosystem) and the four ecosystems. Choosing ... | test_05_dashboard (2) |
| S2-39  | Dashboard `exposures` "Container. Its children are the exposure rows: the first 50 exposures of `GET /exposures` in the chosen ecosystem, in that o... | test_05_dashboard (1) |
| S2-40  | Dashboard row parts: `-package` "The ecosystem and the package, as `heron libz`"; `-version` "The exposure's `version`"; `-due` "The exposure's `fi... | test_05_dashboard (3) |
| S2-41  | Dashboard "Before `dashboard-open` succeeds, no `summary-*` or `exposure-*` element is visible." | test_05_dashboard (2) |
| S2-42  | Dashboard `dashboard-refresh` "Button. Reads the fleet again, keeping the token and the ecosystem filter" | test_05_dashboard (2) |
| S2-43  | A starting policy "The version an upgrade moves to is the oldest that closes the exposure and leaves the plan's upgrades taking at most `slots` slo... | test_03_plans_yanks_freezes (4), test_04_restart_transfer_parallel (1) |
| S2-44  | A starting policy "with every package in its ecosystem, every version compared in that ecosystem's order, ... no deployment frozen on the plan's da... | test_03_plans_yanks_freezes (1) |
| S2-45 **HR** | §2 "State survives a restart ..." and §12 "A repeat is recognised after a restart", for the stage-2 records | test_04_restart_transfer_parallel (3) |
| S2-46  | §5 and §12 check order and §3 days, for `POST /yanks` and `POST /freezes` | test_03_plans_yanks_freezes (2) |
| S2-47  | §13 "After an import, the service behaves as the exporting one would have", for a stage-2 export | test_04_restart_transfer_parallel (3) |
| S2-48 **HR** | §2 "Concurrent requests: up to 50 in flight", with "the same version" and the new POSTs | test_04_restart_transfer_parallel (7) |
| S2-49  | Stage 2 opening "The stage-1 requirements continue to apply, with the changes below." | make_plan (1) |

**Slice 1 result:** no failure and no missing test. Next: the high-risk rows checked from source (slices 2 and 3), the over-limit body and restart checks, then the driver with my own seeds.

## Slice 2: high-risk rows, from source on the frozen clone (versions, plans, yanks, freezes)

**How it was run:** I reran my early probes unchanged against the frozen clone's `stage-2/`. The code under test is now the gated tree, with the answer-time changes in it.
- Each probe starts `python -m app` itself on port 18471 with a fresh DATA_DIR (Popen), restarts it on the same folder where a check needs it, and stops it by PID.
- Port 18471 was free after each run.

| Probe | Result | Raw |
|---|---|---|
| `audit-g1/g1_probe.py` (Ecosystems, Versions) | TOTAL 67 checks, 0 failed (exit 0) | `audit/g1-rerun-bb5ff0d.out` |
| `audit-g2/g2_probe.py` (Plans, Yanks, Freezes, starting policy; both policies) | TOTAL 173 checks, 0 failed (exit 0) | `audit/g2-rerun-bb5ff0d.out` |

These are the same counts as on 78f6e2a and a8183c6.

**Order is observed from outside the service.** A range `[a, b)` gives 201 when a is older than b, and 422 when the pair is reversed. "The same version" is observed through 409 already_released and a range `[a, b)` refused 422.

| HR row | spec sentence tested | checks (all PASS) |
|---|---|---|
| S2-08 | "Two versions are the same version when neither is older than the other, even when they are written differently ... every rule about a released version means the same version, not the same text." | G3d, G10a–j: heron `1.0`=`1.0.0` and `0!2.0`=`2.0.0.0.0`; wren `+a`/`+b`; crane `1.2`=`1.2-0`, `0:1.2`=`1.2`, `1.010`=`1.10`, `1.0-00`=`1.0`. Each gives 409 already_released and a 422 range. unknown_release is judged by the same version. Y4 and Y7: a yank names the release as released and is refused already_yanked by another writing. P3: the upgrade names the release's text. S2-48 (same version at once) is in slice 3. |
| S2-14 | wren order 3: "two numeric identifiers as numbers, two alphanumeric identifiers as strings, and a numeric identifier is newer than an alphanumeric one. A pre-release whose identifiers are all equal to the first identifiers of a longer one is older" | G8b, 8 chains: `alpha < alpha.beta`, `alpha.beta < alpha.1` (numeric newer than alphanumeric), `alpha.1 < beta`, `beta.2 < beta.11`, `Z < a`, `alpha < alpha.0`, `rc.1 < 1.0.0 < 1.0.1-0` |
| S2-17 | heron order 1 and 2: "The epoch, as a number. The release, component by component as numbers, the shorter one taken as followed by zeros." | G8c `9.9 < 1!0.1`, `1.2 < 1.10`, `1.0.0.0.9 < 1.1`; G10a/b zeros and epoch 0 |
| S2-18 | heron order 3 and 4: "`.dev` is older than `a`, which is older than `b`, then `rc`, then no suffix, then `.post`. Two suffixes of the same kind, by their number." | G8c `dev0 < a1 < a2`, `a9 < b1 < rc1 < (none) < post1 < post2`, `1.0.post9 < 1.0.1.dev0` |
| S2-20 | crane order: "by the epoch, as a number, then the upstream parts, then the revisions"; "A version without a revision has revision 0"; "Two digit runs compare as numbers; an empty run is 0." | G8d `9.9 < 1:0.1`, `1.2 < 1.2-1`, `1.9 < 1.10`, `1.0~rc1-1 < 1.0-1`; G10e–h |
| S2-21 | crane order: "`~` is older than the end of a run, which is older than any letter; letters are older than `.`, which is older than `+`. Letters compare as strings." | G8d `1.0~rc1 < 1.0 < 1.0a < 1.0.1 < 1.0+b`, `1.0~~ < 1.0~`, `1.0A < 1.0a`, `1.a < 1.+`, `1.0-1~ < 1.0-1` |
| S2-22 | Plans: "the upgrades of one wren, heron or crane package to the same version take one slot together, on however many deployments. Each upgrade of a plain package takes a slot of its own." + rule 3 slots | P1 at slots 3/2/1/0 (4 upgrades to heron 2.1 in one slot at slots=1); P2: three plain upgrades to one version with slots=2 give exactly 2; P3. Every plan goes through `valid()` (rule 3 by slots and rule 4). Both policies. |
| S2-27 | Yanks: "From the yank on, no plan upgrades to the yanked release ... A scan may still report a yanked release." | Y11 (the plan after the yank), Y16 (the yank's own day), Y12 (a scan of a yanked release gives 200), Y13/Y18 (after a restart, still no upgrade to 2.0, 2.1 or 3.0), Y17 (20 yanks at once: one 200 and nineteen already_yanked) |
| S2-32 | Freezes: "A deployment is frozen on every day from `from` to `until` of each of its freezes. On a day it is frozen, a plan has no upgrade of it, whatever its windows" | F12 on days 10 (from = day), 12/13/15 (first, middle and last day, until inclusive), 16 (free on until+1), 20 (ops freeze), 21, and 30 (the raced freeze, after a restart). The exact plan checked on each day, in both policies. |

**Slice 2 result:** 240 checks, 0 failed. Every high-risk row above is sound on the gated code. Next: S2-33, S2-45 and S2-48, the over-limit body, the restart of every kind of record, the dashboard at two widths, and the driver with my own seeds.

## Slice 3: S2-33, S2-45 and S2-48, the over-limit body, the restart, the dashboard, and own probes

All runs were from source on the frozen clone, on port 18471 (and 18472 for the stage-1 service), each with a fresh DATA_DIR, stopped by PID. The ports were free afterwards.

| Run | Result | Raw |
|---|---|---|
| `audit-g3/import_probe.py` (stage-1 export into stage-2) | TOTAL 37 checks, 0 failed | `audit/import-rerun-bb5ff0d.out` |
| `audit-g3/run_dash.py` → `tools/dash_check.py --setup`, 1280 and 390 px | TOTAL 70 checks, 0 failed | `audit/dash-bb5ff0d.out`, pictures in `audit/shots-bb5ff0d/` |
| `audit/s2_audit_probe.py` (over-limit body, restart, own probes) | 11 checks, FAILED 0 | `audit/s2-audit-probe-bb5ff0d.out` |

### HR rows
- **S2-33** (Upgrades: "`POST /_test/import` also accepts a document exported by the stage-1 service. Every package in it is in `plain`, and the quarter continues from where the export left it. A response completed before the export is repeated exactly"): import probe 37/0. Every package is plain, the day and plans are kept, every stage-1 key repeats its stage-1 answer byte for byte with no `ecosystem` added, and a foreign document is 422 with no change.
- **S2-45** (§2 "State survives a restart" and §12 "A repeat is recognised after a restart", for the stage-2 records): the gate's `restart_probe_s2.py`, pointed at the service from source.
  - 20 keyed POSTs: releases in four ecosystems, a refused duplicate, two advisories, two scans, exploited, a change, a token, a freeze, a yank, a refused yank, and a plan. Plus 6 reads.
  - Then a hard kill (TerminateProcess) and a start on the same folder.
  - Result: **BAD 0**. Every key repeats its first answer, the refusals included. The reads are equal. The old token gives 401. The yank is still refused already_yanked. The stale day is refused. The day-5 plan leaves out the frozen d1 and the yanked 2.0.
  - This is the "records kept only to recognise a repeated call" check: the two refused keys replay their refusals.
- **S2-48** (§2 "Concurrent requests: up to 50 in flight", with "the same version" and the new POSTs):
  - test_04 `test_two_writings_of_one_version_at_once`: ok in both policies (slice 1).
  - g2 Y17: 20 yanks at once give one 200 and nineteen already_yanked (slice 2).
  - Own probe C1 below.

### Over-limit body (the check made every time)
- DECISIONS.md, the Builder's ruling: "Oversized or length-less body? 422 validation_failed at once from Content-Length (2 MiB; 512 MiB for /_test/), connection closed". A27 adds: "keep answering other requests within 1 s while it is stalled".
- **A1:** I sent a Content-Length of 3 MiB + 1 with headers only, and the body never came. Each of `/releases`, `/advisories`, `/yanks`, `/freezes`, `/deployments/d1/scans` and `/plans` answered **422 within 0.001 s**.
- **A2:** I held 20 stalled 10 MiB `/yanks` declarations open. 20 `/health` calls took at most 0.029 s.
- **A3:** exactly 2 MiB declared is not refused for its size. The service waits for the body, and my socket gave up after 5 s.

### Own probes (3 of the 5 allowed)
1. **C1: race of writings.** 20 wren releases of `librace` at once, written `1.0.0+b0` … `1.0.0+b18` and `1.0.0`. Build metadata is ignored, so all 20 are the same version. Result: one 201 and nineteen 409 already_released. PASS.
2. **C2: one key, two bodies at once.** 10 freezes raced on one Idempotency-Key, with from 1 or from 2. Result: five identical 201s, and the rest 409 idempotency_key_reuse. Nothing else. PASS.
3. **C3: interrupted call.** I sent half a release body, then the client hung up. Then the same key with the whole body gave 201, so nothing was recorded from the half. Another key for the same version then gave 409 already_released. PASS.

### Dashboard (S2-34..S2-42), in a real browser at 1280 and 390 px
- dash_check gave 70/0. Its checks:
  - every state the text names (before open, wrong token, open, filter heron, after refresh);
  - the five figures read against `/summary`;
  - 50 rows in API order read against `/exposures`;
  - the state ranked exploited > overdue > open;
  - refresh keeps the filter and the token;
  - no reload or navigation, and no other host asked.
- **Measured:**
  - no sideways scroll at either width (scrollWidth = clientWidth);
  - the token input has a label;
  - focus shows a solid 3 px outline;
  - the worst text contrast is 5.59.
  - Page height when open: 2587 px wide and 4094 px narrow, about 1.6×.
- **Looked at:**
  - `1280-4-filter-heron.png`: summary cards, then a table with named columns (Deployment, Advisory, Package, Version, Fix by day, State) and coloured state chips. The note under it says there are more rows in heron.
  - `390-3-open.png`: the cards in a 2-column grid and the rows as compact two-line items. The state and days late stay visible.
  - Both screens look finished and balanced. The page files are unchanged since ad7e5f9 (g3).
- Pictures, all in `reviews/stage-2-raw/audit/shots-bb5ff0d/`: `1280-1-before-open.png`, `1280-2-wrong-token.png`, `1280-3-open.png`, `1280-4-filter-heron.png`, `1280-5-after-refresh.png`, `390-1-before-open.png`, `390-2-wrong-token.png`, `390-3-open.png`, `390-4-filter-heron.png`, `390-5-after-refresh.png`.

**Slice 3 result:** 118 checks (37 + 70 + 11), 0 failed. Next: the Spec Tester's driver with my own seeds.

## Slice 4: the Spec Tester's driver with my own seeds
I ran `tools/drive_s2.py` from the frozen clone against `stage-2/` from source. The driver starts the service on a free port with a fresh data folder, kills it hard in the middle of sequences, and stops it by its handle. With `--src1` set, every fourth sequence takes over a stage-1 state by export and import.

| Seeds (mine) | Policy | Result | Raw |
|---|---|---|---|
| 48213, 20 sequences × 120 steps | baseline: every plan equals the model's starting-policy plan | 2400 steps, **0 with a difference**, exit 0 | `audit/drive-baseline-48213.txt` |
| 90641, 20 sequences × 150 steps | unset (`ahead`): every plan checked against rules 3 and 4 as stage 2 writes them | 3000 steps, **0 with a difference**, exit 0 | `audit/drive-unset-90641.txt` |

## Audit result on bb5ff0d (stage-2/ = 31085ad): PASS
- **Coverage:** a test in tests/stage-2 names 48 of the 49 rows. S2-49 is covered by `tools/s1_on_later.py`, which the gate ran. No missing test.
- **Agreement:** the team suite gives 127 OK in both policies, so the Builder's service gives the Spec Tester's example answer on every row. The two dabe00d tests pass in both policies.
- **High-risk rows** S2-08, 14, 17, 18, 20, 21, 22, 27, 32, 33, 45 and 48 are sound on the gated code. Probe checks: g1 67/0, g2 173/0, import 37/0, restart BAD 0, and C1 plus test_04 for S2-48.
- **Every-time checks:**
  - An over-limit body is refused 422 within 1 ms on every stage-2 POST, and other calls stay fast while it stalls.
  - Every record kind survives a hard kill, the key records included.
- **Own probes:** 3 of the 5 allowed, all PASS.
- **Dashboard:** 70/0 at 1280 and 390 px. No sideways scroll, a label on the input, visible focus, and contrast at least 5.59. Ten pictures are kept.
- **Driver:** 0 differences on seeds 48213 (baseline) and 90641 (default).
- **File size:** no source file is over about 300 lines; the largest is 278.
- **Totals:** 1,135 runs counted from the commands in this step: 127 + 127 suite, 2 + 2 named, 67, 173, 37, 70 and 11 checks, plus 5,400 driver steps. 0 failed.
- Nothing goes to the Builder and nothing to the Spec Tester. Planted bugs are next.
