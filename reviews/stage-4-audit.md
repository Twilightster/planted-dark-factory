# Reviewer: stage 4 rule audit on 7c02c5f: PASS, no findings

**Asked:** Lead 29fc2c2d, review step 2. Stage 4, folder `stage-4/`, commit 7c02c5f.
**Measured against:** RULES S4-01..43; my list D1–D25; rulings R4-a..g; the Builder's G1–G3 choices in DECISIONS.
**Clone:** the gate clone, `%TEMP%\rev-c10-gate-s4-7c02c5f`, HEAD 7c02c5f, not rebuilt.
**Service:** run from source (`python -m app`) on my own ports 18580–18591, each with a fresh DATA_DIR, stopped by PID. Nothing is left running.
**Raw output:** `reviews/stage-4-raw/audit-7c02c5f/`.

## Slices
| Slice | Commit | What ran | Result | Raw |
|---|---|---|---|---|
| A | 0d7b4ca | g1 probe (S4-01..15) and g2 probe (S4-16..24 plus U1a/U1b/U2) on 7c02c5f | 52 PASS / 0 FAIL; 37 PASS / 0 FAIL | `g1-probe.txt`, `g2-probe.txt` |
| B | a71b1a5 | g3 probe (S4-25..42), 2 own probes, seat check (a) | 33 PASS / 0 FAIL | `s4_g3_probe.py`, `g3-probe.txt` |
| C | 29403f7 | dashboard in Chromium at 1280 px and 390 px (`tools/dash_check.py --setup`) | 70 checks, 0 failed | `run_dash.py`, `dash.out`, `shots/` |
| D | this commit | Spec Tester driver `tools/drive_s4.py` (553c0f1) with seeds I chose, earlier stages started for takeovers | 0 differences | `drive-*.txt` |

## Rows
Every check in the probes carries its RULES row in its name; the probe files quote each value RULES gives.

| Row(s) | Rule area | How checked | Result |
|---|---|---|---|
| S4-01..S4-07 | amendments: severity changes, fix_by, risk, already-withdrawn/stale cases, keys | g1 probe | PASS |
| S4-08..S4-15 | `since` on the flag; exploited from `since` on; withdrawal; summary risk with known=29 → 225; S4-11 → 409 not_exposed | g1 probe | PASS |
| S4-16..S4-19 | severity chain 30/40/70/90 → fix_by 183/93/33/10; a past day keeps its own severity | g2 probe | PASS |
| S4-20, S4-22, S4-23 | Timeline V reads now and in the past; late scan 200 body is the deployment now (R4-a); last_scan_day | g2 probe | PASS |
| S4-21 | late-scan window: day 6 → 200, day 5 → 409 stale_time; 10 request kinds stale on day 19 | g2 probe; acceptance kind in g3 (S4-31) | PASS |
| S4-24 | late-scan errors and keys | g2 probe | PASS |
| S4-25 | `known` validation: 3 good forms and 8 bad forms on /exposures and /summary; tok-t1 → 403; limit=0 → 422 | g3 probe | PASS |
| S4-26 | the knowledge cut: 8 exposure reads and 4 summaries (risk 475/4750/225/0) | g3 probe | PASS |
| S4-27 | known with team tokens, deployment_id, limit and has_more; a 409 does not move the highest day | g3 probe | PASS |
| S4-28 | who may accept: team for its own deployments, ops for any; feed/scan 403; none 401; exact 201 body | g3 probe | PASS |
| S4-29 | 14 bad bodies → 422, nothing accepted; until == day → 201 | g3 probe | PASS |
| S4-30 | 404 not_found and 409 not_exposed cases; the summary day does not rise | g3 probe | PASS |
| S4-31 | acceptance keys: replay after closing, reuse 409, no key 422, keys per token; 403 before body; stale_time even for an unknown deployment | g3 probe | PASS |
| S4-32 | accepted_until = highest until covering the day read; now and as_of; null after expiry | g3 probe | PASS |
| S4-33 | an accepted exposure is not overdue and weighs 0; summaries 375/600/18750/30000 | g3 probe | PASS |
| S4-34 | default policy: plan holds d2; d1 optional; d1 held again after expiry | g3 probe | PASS |
| S4-35 | PLAN_POLICY=baseline: exact plans on days 12, 20 and 21 | g3 probe (separate service) | PASS |
| S4-36 | a planned upgrade not carried out: no scan → nothing changes; planned again | g3 probe | PASS |
| S4-37 | stage-3 export (from the clone's stage-3 run from source) imports; key ka replays the stage-3 201 exactly; already_planned; stale_time | g3 probe | PASS |
| S4-38 | after import: late-scan window and the lowest known come from the document's day; after day 30, 16 ok / 15 stale | g3 probe | PASS |
| S4-39 | stage-1 and stage-2 exports import | driver takeovers of stage-1 and stage-2 states (one each in seed 6143) and the gate's tests/stage-4 | PASS |
| S4-40 | restart (hard kill): 17 reads the same, keys ka/ks/kf/kc/kw replay; second withdrawal 409 withdrawn | g3 probe; the gate's container restart (BAD 0) | PASS |
| S4-41 | export → reset → import gives the same; a foreign document → 422, nothing changes | g3 probe | PASS |
| S4-42 | 50 at once in under 1 s (slowest 0.150 s); 20 acceptances with one key → 20 identical 201s; amendment plus 19 withdrawals → 1 withdrawal 200, 18 withdrawn | g3 probe | PASS |
| S4-43 | earlier stages' tests unchanged | counts from the gate (s3 25, s2 16 + 7 Playwright, s1 49), equal to the Builder's report. Judging them is with the Spec Tester, per the Lead. | recorded, not judged here |

**D1–D25, R4-a..g and G1–G3:** each is exercised by the rows above:
- R4-a: S4-22 late-scan body;
- R4 rulings on known and late scans: S4-25..27 and S4-38;
- the Builder's G1–G3 choices: the policy version in U1b, and the default plan in S4-34.

No value differs from DECISIONS.

## Seat checks
- **(a) Oversize input.** A POST declaring Content-Length 50 MB that sends 1 byte is refused within seconds on each probe:
  - /advisories and scans: g1, g2;
  - /acceptances: g3. Each was refused in 0.00 s.
- **(b) Every record kind survives a restart.** Hard kill on Timeline V with keys (S4-40). The records are releases, scans (including late ones), advisories, amendments, withdrawal, flag with `since`, acceptance, and the key records. The yank, freeze and plan kinds are covered by the gate's container restart (17 kinds, BAD 0).

## Own probes (2 this step; P-d, P-e at the early audit)
- **P-f:** an acceptance and a closing scan of the same day sent at once. The scan → 200; the acceptance → 201 or 409 not_exposed; nothing stays open. PASS.
- **P-g:** an acceptance on the opening day with until = that day. at as_of 3, accepted_until is 3 and risk is 0. After a release on day 4 it is null and risk is 225. PASS.

## Dashboard (slice C)
- **Pictures:** Chromium at 1280×900 and 390×900, 5 states each, in `shots/`:
  - 1280-1-before-open, 1280-2-wrong-token, 1280-3-open, 1280-4-filter-heron, 1280-5-after-refresh;
  - the same five at 390.
- **Measured:**
  - no sideways scroll (scrollWidth equals clientWidth at both widths);
  - worst text contrast 5.59;
  - focus outline 3 px solid;
  - labelled inputs;
  - values equal to GET /summary and /exposures without a reload;
  - refresh keeps the token and filter;
  - no other host contacted.
- **Page height:** open, the page is 2587 px wide and 4094 px narrow, 1.6×. This is the same as at the stage-2 and stage-3 audits.
- **Looked at as a whole:**
  - the wide table has named columns;
  - the narrow view is cards with the state badge on the right;
  - the footer says only the first 50 are shown and the ecosystem filter narrows the list.
  - Stage 4 adds nothing to the page in its text, and the page is unchanged since stage 3.

## Driver (slice D), my seeds
| Seed | Policy | Sequences / steps | Differences | Raw |
|---|---|---|---|---|
| 6143 | baseline (plans equal to the starting policy) | 12 / 1440 | **0** | `drive-baseline-6143.txt` |
| 9277 | unset (plans checked against rules 3 and 4) | 12 / 1440 | **0** | `drive-unset-9277.txt` |

- Seed 6143 included: 147 known reads; 59 reads while accepted; 29 late scans; 54 plans on a day with an acceptance; takeovers of stage-1, stage-2 and stage-3 states, 1, 1 and 2.
- "known refused below the imported document's day" was hit 0 times by the driver. The g3 probe covers it (S4-38).

## File size
- policy_common.py is 298 lines and state.py is 288. Both are near the 300-line note but under it.
- No source file is over 300.

## Results
- **To the Builder:** no findings.
- **To the Spec Tester:** no RULES row lacks a test (tests/stage-4 test_04..test_08 name S4-25..42). Two of my probes have no test; neither is required by a row:
  - P-f (an acceptance racing a closing scan);
  - P-g (an acceptance on the exposure's opening day with until = day).
