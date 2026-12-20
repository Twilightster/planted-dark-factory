# Reviewer early audit, stage 3 group 1 (Requirements, Top-level packages) on f3fadbb — PASS, 1 missing test

**Setup**
- Frozen clone at f3fadbb: `%TEMP%\rev-c10-g1-s3-f3fadbb`. The service ran from `stage-3/` source on my own ports, 18477–18479, with a fresh data folder each time. Each service was stopped by its own PID.
- `git diff f3fadbb c39eaa4 -- stage-3` is empty, and so is `git diff f3fadbb 71c492b -- stage-3`, so the tests below ran against the same code.
- Raw output is in `reviews/stage-3-raw/audit-g1/`: `s3_g1_probe.py`, `probe.txt` (final run), `tests-s3-slice1.txt` and `tests-s3-slice2.txt`.

## 1. Audit against RULES S3-01..S3-18 and my items C1–C10 (`probe.txt`: 38 PASS, 0 FAIL)

| Row / item | Check (each from the row's example, plus my additions) | Result |
|---|---|---|
| S3-01 / C1, C5 | The text's example gives 201, with `requires` exactly as sent. A replay with the same key gives the identical answer | PASS |
| S3-02 / C1 (PB1 row) | 10 entries give 201 and all ten are shown. 11 entries on day 7 give 422 validation_failed. After that, app 1.0.1 with 10 entries on **day 1** gives 201, so nothing was released and the day did not rise to 7 | PASS |
| S3-03 / C5 | No `requires` gives `"requires":[]`, and the whole plain record is equal. Heron with `[]` gives `[]` | PASS |
| S3-04 / C1, C6 | 26 bad shapes each give 422. Among them: `null`, `{}`, a string, a number; an entry that is a string, number, null or list; no `package` or no `range`; an extra field (`note`, and `ecosystem`, per the DECISIONS reading); a package of `Libz`, `""`, 7, null or 65 characters; a range of null, `[]` or a string, a missing `fixed`, an extra field, a number bound, introduced > fixed; wren `1.0.0`..`1.0.0+b` (the same version); `01.0.0`. Afterwards app 1.0.0 still gives 201 | PASS |
| S3-05 / C2 | Heron `2.0rc1`..`2.0` gives 201. `2.0`..`2.0.0`, `2.0.post1`..`2.0` and wren text each give 422. [-, -) gives 201. Bounds come back as written, `1.0`/`2.0.0.0`. A plain bound `2.0` gives 422. Mine: crane `1:0.1`..`2.0~rc1` gives 422 (epoch) and `2.0~rc1`..`2.0` gives 201 | PASS |
| S3-06, S3-07 / C3 | Requiring its own package gives 422. The same package twice gives 422. Three different packages give 201, **shown in the order sent** (`zz, libz2, libz`, Lead reading 2) | PASS |
| S3-08 / C4 | Requiring `ghost`, which has no release, gives 201. The scan gives 200, and the deployment shows app only | PASS |
| S3-09 | Check order: a team token with bad `requires` gives 403. Bad `requires` on a released version gives 422. A repeat with `requires` gives 409 already_released, and the first record stands, so via is `[libz]`. A stale day gives 409 stale_time | PASS |
| S3-10 / C7 | Heron api `1.0.0` (the same as `1.0`) requires libz, so via is `[api]`. api `2.0` requires nothing, so via is `[libz]`. Mine: a scan of an unreleased api `3.0` gives 409 unknown_release (stage-1 rule) and via is unchanged | PASS |
| S3-11 / C8 | The spec example: via `[api, worker]` with version 1.4.0 in wren. An advisory on top-level api gives `[api]` | PASS |
| S3-12 / C9 (PB3 row) | The diamond app → mid → libz with app → libz gives via `["app"]` for L1, M1 and P1. app is named once and mid not at all | PASS |
| S3-13 / C8, C10 | With mid not run, via is `[libz]`. A requirement that does not hold still counts, so via is `[api]` | PASS |
| S3-14 / C9 | The cycle aa ↔ bb gives via `[]`. Adding cc, which requires aa, gives `[cc]` | PASS |
| S3-15 / C9 | Package order is string order: `a, a-b, a10, a9, ab, b` | PASS |
| S3-16 / C6 | Wren api → libz gives (d1,L1) via `[api]`. Heron libz in the same deployment is top-level, so (d1,H1) via is `[libz]` | PASS |
| S3-17 / C10 | After the day-4 scan the row shows version 1.0.5 and via `[libz]`, with opened_day 2 and fix_by unchanged (the same exposure) | PASS |
| S3-18 / C10 | via `[libz]` on a plain exposure, also with `deployment_id`, `ecosystem=plain`, a team token and `limit=1` | PASS |

**My own probes**
- **OWN1, unusual order.** api moves in, then out, then in again, then to a version that requires nothing. via goes `[api]`, `[libz]`, `[api]`, `[libz]`, and it is one exposure throughout, opened on day 0. PASS.
- **OWN2, parallel.** 20 releases of one version at once, each with requires and its own key, give one 201 and nineteen 409. 10 releases with the same key and body at once give 10 identical 201s. PASS.
- **Always checked: size limit.** `/releases` declaring 3 MiB+1 and sending nothing is refused 422 within 3 s. PASS.
- **Always checked: restart.** After a hard kill, a release with `requires` under key rk1 replays its 201 with `requires`. The exposure list, with `via`, is equal, and api 1.0.0 is still released (409). PASS.

**Probe faults, corrected and not counted against the build:**
1. My first run passed `None` as "leave the field out", so `requires: null` was never sent. With an explicit null it gives 422.
2. My first OWN1 and the first C7 check scanned an unreleased version. The service rightly refuses that with unknown_release, which is a stage-1 rule. Both checks were rewritten on steps that are allowed.

## 2. tests/stage-3 against f3fadbb's stage-3
| Tests at | Result | Raw |
|---|---|---|
| c39eaa4 (slice 1, test_01, S3-01..09) | Ran 35 tests, **OK** | `tests-s3-slice1.txt` |
| 71c492b (slices 1 and 2, adding test_02 via, S3-10..18) | Ran 49 tests, **OK** | `tests-s3-slice2.txt` |

The tests name all 18 rows, S3-01 to S3-18.

**Missing test, for the Spec Tester.** Lead reading 2 (DECISIONS) says one test asserts the order of `requires` on a two-entry list. At 71c492b none does:
- every list with more than one entry is compared through `by_name` (sorted), at test_01 lines 13, 48 and 72;
- the exact-record comparisons (lines 62 and 216) use one-entry lists.

A service that sorted `requires` would pass every current test. My probe checks it, and f3fadbb keeps the order sent.

## 3. Notes
- Source size: the largest files are `policy_common.py` with 284 lines, `state.py` with 243 and `policy_group.py` with 181. None is over about 300. `requires.py`, which is new, has 103.
- Nothing goes to the Builder.

## Result
**Group 1 PASS on f3fadbb:**
- 38 of 38 probe checks pass;
- 49 of 49 tests/stage-3 pass;
- the restart and size-limit checks pass.

One missing test goes to the Spec Tester: the `requires` order on a two-entry list.
