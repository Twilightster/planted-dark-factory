# Reviewer: stage 4 verdict on the final commit e0effbc: **PASS**

**Asked:** Lead e785cc0d, review step 6.

**The commit:**
- e0effbc exists.
- From 7c02c5f (the gated, audited and bug-planted code) to e0effbc, only these files changed:
  - `planner.py`, `policy_ahead.py`, `policy_waived.py` (new) and `trust.py` (new);
  - README, RUN and STATE;
  - `tests/test_s3_bundle.py`, and two new tests, `test_s4_trust.py` and `test_s4_waived.py`.
- The six files holding the eight planted bugs show 0 diff lines (step 5, a43433b).

**Clone:** a fresh clone at e0effbc, outside the repo, at `%TEMP%\rev-c10-verdict-s4-e0effbc`. Its tree is clean: 0 untracked or ignored files in stage-4. It serves the same purpose as a clean archive, and the harness needs a git revision.

**Raw output:** `reviews/stage-4-raw/verdict-e0effbc/`.

**Heavy-run rule:** the harness started only after the heavy count read 0.

## The full gate, run once on e0effbc

### 1. Harness, default mode, new --out
`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-verdict-s4-e0effbc --stage 4 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-verdict-e0effbc`

The report's lines, from `harness-console.txt`:
```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-verdict-e0effbc\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-verdict-e0effbc\stage-2.log)
  stage 3: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-verdict-e0effbc\stage-3.log)
  stage 4: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s4-verdict-e0effbc\stage-4.log)
highest contiguous stage: 4
claimed stage: 4 on the shipped checks
```
- **`report.json`:** revision e0effbc5a5f977bb39b74ba34c64f5b4300bb704, mode host, state completed, highest_contiguous 4, claimed_stage 4.
- **`stage-N.counts.json`:** 8/8, 12/12, 6/6 and 6/6 passed, with 0 failed, 0 leaks and 0 fabrications.

**PASS:** each of stages 1, 2, 3 and 4 shows as passed on its own line.

### 2. Container, network off
- **Build:** from the clone's `stage-4/`, `docker build --network none -t rev-c10-s4:e0effbc .` exited 0. The image is sha256:80670c5100… (`container-build.txt`).
- **Run:** `docker run -d --network none -e PORT=8080`. It showed NetworkMode=none and Running=true, and `/health` answered 200 `{"status":"ok"}` from inside.
- **Restart with records:** the same probe as at the 7c02c5f gate (`restart_probe_s4.py`, `container-run.txt`).
  - It made 17 keyed POSTs, one of each record kind stage 4 keeps, including a late scan, an amendment, a withdrawal, a flag with `since`, an acceptance, a yank, a freeze and a plan.
  - Then `docker kill` and `docker start`, after which health was 200 again.
  - All 12 reads were SAME, and all 17 keys replayed their first answer. That is 29 SAME, **BAD 0**.

**PASS.**

### 3. Tests run inside the container
The clone's `tests/` and `stage-1..3/` were copied in. The tests ran with `BASE_URL=http://127.0.0.1:8080`, `SERVICE_SRC=/srv` and `STAGE1/2/3_SRC=/t/stage-N`.

| Suite | Policy | Result | Raw |
|---|---|---|---|
| tests/stage-4 (now 62 tests, with test_10) | unset (default `sharp`) | **Ran 62, OK (skipped=1)**. The skip is S4-35: "run with PLAN_POLICY=baseline". | `container-stage4-tests.txt` |
| tests/stage-4 | PLAN_POLICY=baseline (in a second container started with it, and in the tests) | **Ran 62, OK** | `container-stage4-tests-baseline.txt`, `container-baseline-run.txt` |
| tests/stage-3, unchanged | unset | Ran 127, failures=25 | `container-stage3-*.txt` |
| tests/stage-2, unchanged | unset | Ran 127, failures=23, skipped=4 | `container-stage2-*.txt` |
| tests/stage-1, unchanged | unset | Ran 177, failures=49 | `container-stage1-*.txt` |

- **Earlier stages:** the failing test names are byte-for-byte the same as at the 7c02c5f gate, checked by `cmp` against `gate-7c02c5f/container-stageN-failnames.txt`.
- **S4-43** (these failures are the four kinds DECISIONS quotes) was accepted by the Lead at 06:06 (ea484f7). Nothing in it has changed since then.

**PASS.**

### 4. Trees of stages 1–3 unchanged since their verdicts (`trees.txt`)
| Folder | Verdict commit | Tree then | Tree at e0effbc |
|---|---|---|---|
| stage-1 | 90a0d3c | 39842354e223… | 39842354e223… SAME |
| stage-2 | 1e0bd11 | 34c8ea4a0988… | 34c8ea4a0988… SAME |
| stage-3 | b6502d8 | 8d3d742fb446… | 8d3d742fb446… SAME |

- `stage-4/` tracks 85 files and holds no `.git`.

**PASS.**

## Done-when lines (PLAN.md stage 4, 1–13)
| # | Line | Result | Evidence |
|---|---|---|---|
| 1 | stage-4 is a plain copy carried forward; stage-3 not edited; harness stages 1–4 pass, claimed 4 | PASS | §1 and §4 above |
| 2 | amendments, withdrawal, 409 withdrawn, record fields | PASS | audit S4-01..S4-10 (e0effbc does not touch these files); tests/stage-4 here |
| 3 | `since` on a flag | PASS | audit S4-08..S4-15 |
| 4 | exposures over time, moments, opened_day | PASS | audit S4-16..S4-18 |
| 5 | fix_by by the severity on the day read; the past as known now | PASS | audit S4-19, S4-20 |
| 6 | late scans, 14 days, last_scan_day | PASS | audit S4-21..S4-24 |
| 7 | `known` | PASS | audit S4-25..S4-27 |
| 8 | accepted risk | PASS | audit S4-28..S4-33; test_10 |
| 9 | upgrades that fail | PASS | audit S4-36 |
| 10 | stage-3 import | PASS | audit S4-37, S4-38 |
| 11 | starting policy as PLAN_POLICY=baseline | PASS | audit S4-35; tests/stage-4 under baseline here (62 OK) |
| 12 | stage 1–3 rules still hold; earlier tests fail only where DECISIONS says | PASS | §3; S4-39..S4-43; the dashboard at the audit (70/0) |
| 13 | plan loss measured for both policies; the improved one is lower and breaks no rule | PASS | step 5 (68cce20): 0.3788 over 12 quarters, lower on each, 0 broken |

## Rules S4-01..S4-43
**All PASS.** Each row was checked at the rule audit on 7c02c5f (`stage-4-audit.md`, e07a608), against the service run from source. The audit table names each row, the check that tested it and the result.

Since 7c02c5f, only the plan and policy files changed. The rows they serve are rechecked here:
- **S4-34 and S4-35 (plans):** tests/stage-4 passes under both policies.
- **S4-42 (50 at once):** passes in tests/stage-4.
- **S4-40 (restart):** the container probe gave BAD 0.

## Planted bugs (8; RULES PB rows), on 7c02c5f, in files unchanged at e0effbc
| PB | Row | Harness (job's tests) | Team's tests (tests/stage-4, both policies) |
|---|---|---|---|
| PB-10 | S4-10 | missed | caught: `test_s4_10_a_withdrawn_advisory_takes_no_amendment_withdrawal_or_flag` |
| PB-18 | S4-18 | missed | caught: `test_s4_18_opened_day_is_the_day_of_the_first_moment` |
| PB-19 | S4-19 | caught: `test_a_small_quarter_with_revisions_adds_up` | caught: `test_s4_19_fix_by_follows_the_severity_on_the_day_read` |
| PB-21 | S4-21 | caught: `test_a_late_scan_rewrites_the_days_it_covers` | caught: `test_s4_21_a_scan_may_be_up_to_14_days_late_and_nothing_else` |
| PB-22 | S4-22 | missed | caught: `test_s4_22_a_late_scan_holds_only_until_the_later_scan` |
| PB-26 | S4-26 | caught: `test_a_small_quarter_with_revisions_adds_up` | caught: `test_s4_26_known_cuts_by_the_order_of_acceptance` |
| PB-32 | S4-32 | missed | caught: `test_s4_32_accepted_until_is_the_highest_until_covering_the_day_read` (and test_10's `test_s4_32_s4_33_an_acceptance_of_the_opening_day_alone`) |
| PB-40 | S4-40 | missed | caught: `test_s4_40_the_stage_4_records_survive_a_hard_kill` |

- **Caught by the tests that came with the job:** 3 of 8.
- **Caught by the team's own tests:** 8 of 8.
- **Unobservable:** none.
- **Reports:** `stage-4-pb-7c02c5f.md` (51b44d0, efd6998).

## Measurement and answer time (step 5, 68cce20)
**world_4, seeds 7–9, all four profiles, 12 quarters per policy:**

| Version | Total loss | Share of the starting version |
|---|---|---|
| Starting version (PLAN_POLICY=baseline) | 3610188434 | 1 |
| Improved version (`sharp`) | 1367569674 | **0.3788** |

- `sharp` is lower on every quarter, and 0 of 24 quarters broke.

**Answer time:**
- Default size: slowest answer 0.394 s.
- The largest shared quarter (seed 2), run to the end: slowest answer **0.632 s**, which is under 0.8 s. No rule was broken.
- **No answer-time fault is open.**

**The ways the Builder's notes measure** (NOTES-builder at e0effbc, "Measured", seed 1, all four profiles, share of baseline):
- bundle 0.4690, doubt 0.4389, late 0.4547, hold 0.4343, calm 0.4302, quick 0.4223 and sharp 0.4277.
- crew, both, spell, wait, even, clear, fresh and mind were measured on fewer profiles.
- That is seven ways measured on all four profiles, more than the three required.
- sharp and quick were also measured on seeds 4–6.

**Figures:**
- `trust.py` learns its rates from the service's own records: the shares of offers carried out, smoothed by +1.
- Its fixed values come from the text (`WAIT = 15` = 14 days late + 1) or are its own settings (fade 0.25/0.5, age 10, two standard deviations).
- I found no figure in it that is a measured rate stated as a constant.

**File size:** `trust.py` is 239 lines and `planner.py` 171. No source file is over 300 lines.

## Verdict: **PASS** on e0effbc
- Every done-when line and every rule passes.
- The full gate passes on this exact commit: harness stages 1–4 pass, the container builds and runs offline, records survive a kill and start, tests/stage-4 is OK under both policies, and the stage 1–3 trees are unchanged.
- All 8 planted bugs were caught by the team's tests.
- The improved version measures 0.3788 of the starting version, with no rule broken and no late answer.
- No container of mine is left: `rev-c10-s4-verdict-e0effbc` and `-bl` are removed. No process of mine is running.
