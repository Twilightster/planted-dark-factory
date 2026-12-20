# Stage 1 rule audit — commit c22343c — PASS

Service started from source in the fresh clone (`%TEMP%\rev-c10-s1-gate-c22343c\stage-1`, `python -m app`, own port 18471/18472, fresh data folder each run, stopped by its own PID).
Raw: stage-1-raw/audit1.py + audit1-c22343c.out (192 checks), probes1.py + probes1-c22343c.out (24 checks), drive-*.out, loss-*.out.

## Result per rule (28-rule list of stage-1-prep.md)

| # | Rule (§) | Checks run | Result | Team test that pins it |
|---|---|---|---|---|
| A1 | health, PORT (§2, §4) | gate + every start | PASS | test_01, harness |
| A2 | every record survives kill -9 (§2, §12) | gate restart probe: 9 record kinds + replays, container kill/start | PASS | test_07 (hard kill from source, kill mid-write) |
| A3 | reset validation, unchanged on 422 (§4) | 20 bad bodies (crit 0/6/true/3.0, windows []/dup/7, unknown team, dup token/team/deployment, empty token, extra fields at 3 depths, bad id, missing field, malformed JSON) + unchanged | PASS | test_01 |
| A4 | error shape (§4) | every refusal parsed; shape check on 401 | PASS | test_01 |
| A5 | unknown field 422, nested too (§4) | top, deployment, team, range item, package item, exploited body | PASS | test_02, test_03 |
| A6 | check order (§4) | 401>body, 403>body, 404>body, body>key, stale>state, 403 before 404 for team | PASS | test_06 S1-24 a–g |
| A7 | 401/403 table, other team 404 (§5) | 13 checks | PASS | test_01 |
| A8 | POST /tokens (§5) | both/none/role ops/role team 422, unknown team 404, current/own/ops/held-before token 409, rotate, old 401, new works, no token echoed | PASS (1 red line was my own invented `{"feed": true}` body shape; world_1 and DECISIONS use `role`) | test_01, test_06 |
| A9 | stale_time, highest day rises only on 200/201 (§3) | equal day ok, lower 409, refusals 409/422 at higher day do not raise it, -1/"7"/7.0 → 422 | PASS | test_01 S1-13 HR, test_02, test_03 |
| A10 | version grammar, numeric order (§3) | 14 bad strings incl. non-ASCII digit, number type; 0.0.0, 999999999.0.0 ok; 1.9.0 < 1.10.0 exposure + plan target | PASS | test_02, test_04, test_05 |
| A11 | ranges (§3) | intro==fixed, intro>fixed (also numeric 1.10.0/1.9.0) 422, missing key, extra key, 0/11 ranges 422, 10 ok; v==introduced inside, v==fixed outside | PASS | test_02, test_04 |
| A12 | names, ids (§3) | 64/65 chars, leading `-`, upper case, trailing newline, `/` | PASS | test_02 |
| A13 | releases (§6) | 201, already_released | PASS | test_02 |
| A14 | advisories (§7) | body shape exact, already_exists, severity 101/-1/true, likelihood 1001 422, 1000 ok, package without release ok | PASS | test_02 |
| A15 | exploited, GET advisory (§7) | 200, already_exploited, extra field, GET 200/404 | PASS | test_02 |
| A16 | scans (§8) | replace, [] runs nothing, dup 422, unknown version/package 409, unknown deployment 404, last_scan_day null first | PASS | test_03 |
| A17 | record shape, package order (§8) | order `a, a-x, a0, b` | PASS | test_03 |
| A18 | changes (§8) | needs a field, bad windows 422, unknown 404, record/risk/plan use new values, fix_by unmoved | PASS | test_03, test_05 |
| A19 | open/close/reopen (§9) | open via scan and via publication (opened_day = publication day), close on scan, reopen = new opened_day/fix_by, version shown | PASS | test_04 |
| A20 | fix_by bands, overdue strict (§9) | sev 100/90/89/70/69/40/39/0; overdue false at day = fix_by, true at fix_by+1 | PASS | test_04 |
| A21 | GET /exposures (§9) | string order with upper case ids, limit/has_more (incl. exactly-limit → false), after exclusive and non-existing pair, limit 0/501/abc/1.5, after `nope`, `a/b/c`, `/a`, `a/` → 422, unknown deployment 404 | PASS (unknown query parameter is accepted: the spec names none; informational only) | test_04, test_08 |
| A22 | plans, rules 3/4 (§1, §10) | slots 0/1001/-1, already_planned, windows d mod 7, one per deployment+package, no upgrade without a closing release, runs unchanged; code read: `planner.candidates` lists every closable open exposure on a windowed deployment, `baseline` stops only at slots or list end and skips only a taken (deployment, package) → rule 4 holds; close cache invalidated on every release (state.py:84) | PASS | test_05, driver (plans equal the model's §14 plan) |
| A23 | summary, weights (§11) | risk with overdue ×5 and exploited ×10 at the highest day, new criticality after a change | PASS | test_05 |
| A24 | Idempotency-Key (§12) | missing/empty/201 → 422, 200 ok, replay same, refusal replayed, 422 replayed, other body / other path 409, replay before stale_time, other caller independent, same JSON written differently is a repeat | PASS (1 red line was my probe: an invalid body on another path is 422 because the body is checked before the key, §4 order; with a valid body it is 409) | test_06 S1-61..66 |
| A25 | export/import (§13) | import restores reads, key replay, highest day; foreign doc 422 no change; own doc with a field replaced → 422 no change | PASS | test_07 |
| A26 | 50 in flight < 1 s at full volume (§2) | team test_08 passed at the gate (source and container) | PASS | test_08 |
| A27 | stalled declared body (DECISIONS ruling) | 31 connections declaring 10–100 MB, sending nothing: /summary 0.005 s, 20 health calls max 0.027 s; stalled request answered 422 at once | PASS | **no team test** |
| A28 | world_1 quarters, driver vs model | loss.py seeds 41, 57 (default) and 63 (largest): 0 broken, slowest answer 0.058 s; drive_s1 seeds 7301 (30×120) and 90517 (25×200): 8,600 steps, 0 differences | PASS | — |

Loss of c22343c (starting policy, baseline) with my seeds: 41 → 73,938,026; 57 → 86,103,155; 63 largest → 257,453,442.

## Own probes

| Probe | Result |
|---|---|
| P1 20 parallel POST /plans for one day, different keys, ×3 | exactly one 201, 19× 409 already_planned, each round — PASS |
| P2 20 parallel same key (release; plan), ×3 | all 20 answers identical 201 — PASS |
| P3 key replayed after token change | old token 401 even with a known key; new token replays first answer; other body 409; ops replays its token call after the feed rotated again; replaced token unknown — PASS |
| P4 open and close on one day | open+close same day → none; reopen same day opened_day 3, fix_by 10; summary consistent — PASS |
| P5 12 parallel token claims of one new token (2 teams, feed, scanner), ×3 | exactly one 200, 11× 409 — PASS |

## Code notes
Largest source file state.py 183 lines (no file near 300). Storage: snapshot + fsync'd journal (store.py), a line is on disk before the response.

## Missing team tests (sent to the Spec Tester)
1. A27: a request that declares a body and never sends it must not stop other requests from being answered within 1 s (DECISIONS ruling) — no test.
2. Import of the service's own export with one top-level field replaced by garbage → 422 and no change: test_07 covers foreign documents and a truncated export, not a parseable but altered one (conservative reading of §13 "a document the service did not produce").
(Checked and already covered: non-ASCII digits in versions — test_02 line 20; malformed `after` forms — test_04 line 318.)

Product faults: none.
