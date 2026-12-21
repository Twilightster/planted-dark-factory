# Reviewer: early audit of stage 3, group 3 (Reading the past, Upgrades), on 915336e: PASS, 120 checks, 0 failures

## Scope and setup
- **What was asked:** Lead message a0540108. Audit RULES rows S3-28..S3-42 against the stage-3 text, sections "Reading the past" and "Upgrades".
- **Commit:** a frozen clone at 915336e, `%TEMP%\rev-c10-gate-s3-915336e`. Per Lead 3db021ad, the timing fix (6431777, bc604da) does not touch the `as_of` or import code. `git diff --stat 915336e bc604da` changes only `policy_start.py`, `rule3.py` and `service.py`.
- **How the service ran:** from `stage-3/` source on my own ports, 18512–18519, each run with a fresh data folder. For S3-38 and S3-40, the clone's finished `stage-2/` and `stage-1/` services ran on their own ports. Every service was stopped by its own handle.
- **Script:** `reviews/stage-3-raw/audit-g3/g3_audit.py`, parts A–E, raw output in `part-a.txt` … `part-e.txt`, counts in `counts.txt`. Each check line names its row and quotes the sentence it tests.
- **Fixtures:** timeline T and fleets F and G as written in RULES.md. Where a row gives an example, the expected values are the row's own.
- **Two first tries were my script's mistakes, not the build's.** I kept both logs and fixed the checks before the counted run:
  - `part-a-try1-script-unwrap.txt`: my reader did not unwrap `{"deployment": …}`. The values were already right.
  - `part-b-try1-expected-413.txt`: my check expected 413. DECISIONS.md line 13 says an oversized or length-less body gets 422 validation_failed at once, since the text names no 413.

## Results by rule (sentence → checks run → result)

| Row | Sentence of the text | Checks | Result |
|---|---|---|---|
| S3-28 HR | "`as_of` … an integer from 0 to the highest accepted `day`. Anything else is `422 validation_failed`" | On `/exposures` and `/summary`: 12 and 0 → 200; `13`, `-1`, `1.5`, `abc`, empty, `1e1` → 422 validation_failed. Releases refused on day 20 (409 already_released, 422 own package) leave `as_of=13` at 422. After a fresh reset, 0 → `{"exposures":[],"has_more":false}` and 1 → 422 | **19/19 PASS** |
| S3-29 | "checked after `limit` and `after`" (+ §4 order) | `/summary?as_of=99`: tok-t1 → 403, no token → 401. `limit=0&as_of=0`, `limit=5&after=d1/L9&as_of=99` and `after=x&as_of=0` → 422 | **5/5 PASS** |
| S3-30 HR | "The exposures are those open at the end of that day, with the `version` and `via` they had then." | as_of 1 → []; 3 → exactly the RULES row (1.0.0, via [api]); 4 → 1.0.5, via [libz]; 11 → open; 12 → [] | **5/5 PASS** |
| S3-31 | "`exploited` is whether the advisory's `exploited_day` is at most `as_of`" | as_of 4 → false; 5 and 11 → true | **3/3 PASS** |
| S3-32 HR | "`overdue` whether `as_of` is greater than `fix_by`" | fix_by 9: as_of 9 → false; 10 → true; 3 → false, though the highest day is 12 | **3/3 PASS** |
| S3-33 | "The summary's `day` is `as_of`, and its counts and `risk` are worked out from those exposures with weights on that day" | `/summary` with as_of 1, 3, 5, 6, 7, 10, 12 and without as_of, each equal to the RULES object (risk 0/285/2850/3800/3800/19000/0/0) | **8/8 PASS** |
| S3-34 | "after every request whose `day` was at most `as_of`, and nothing later" (+ §9 a new exposure) | The day-13 scan reopens (d1,L9) as a new exposure, opened 13, fix_by 20. as_of 12 → none; 11 → the old one (opened 2, overdue); 13 → the new one. Two d3 scans on day 13 ([libz] then []) → no d3 row | **5/5 PASS** |
| S3-35 | "Every other query parameter of `GET /exposures` applies as without `as_of`." | `deployment_id`, `limit` / `has_more`, `after`, `ecosystem=heron`. tok-t1 sees only d1; tok-t1 with `deployment_id=d2` → 404 | **6/6 PASS** |
| S3-36 | "`GET /deployments/{deployment_id}` accepts `as_of` too … criticality and windows it had then, … latest scan up to that day …, `last_scan_day` (`null` when there was none)" | d1 as_of 0/3/5/6/11/12: criticality, windows, packages and last_scan_day as in RULES. 13, -1, x → 422. tok-t1 → 200, tok-t2 → 404. `nope?as_of=99` → 404 (DECISIONS) | **12/12 PASS** |
| S3-37 HR | §2 "State survives a restart", §13, for the past and the stage-3 records | After a hard kill (TerminateProcess) and a restart on the same data folder: 12 record kinds keyed on day 12 repeat their first answer, and all 41 reads are equal. The kinds: release with and without requires, plain, refused duplicate, refused own-package, advisory, scan, exploited, change, freeze, yank, token, plan. The reads: as_of 0..12 on the three reads, plus the present. as_of 13 stays 422. kq returns its 201 with requires. The new team token works and the old one gives 401. Plans on days 13 and 14 keep api 1.0.0's libz [-, 2.0.0). Export, reset, import → 204, then all 41 reads equal again | **20/20 PASS** |
| S3-38 | "also accepts a document exported by the stage-2 service … require nothing, … keeps its ecosystem, … continues … A response completed before the export is repeated exactly" | The stage-2 export imports → 204. (d1,H1) is exactly the RULES row. The summary has day 9 and risk 225. kr and kp repeat the stage-2 answers exactly, with no `requires`. heron libz 2.0.0 → already_released. Plan day 9 → already_planned. Day 8 → stale_time. d1 keeps heron 1.9 with last_scan_day 3. A new release → `"requires":[]` | **10/10 PASS** |
| S3-39 HR | "After such an import, `as_of` must also be at least the highest `day` the document records; earlier is `422 validation_failed`." | On all three reads: as_of 0 and 8 → 422 validation_failed; 9 → 200. After a day-11 release: as_of 10 → (d1,H1) with summary risk 225; 11 → 200; 8 → 422; 12 → 422 | **4/4 PASS** |
| S3-40 | Stage 2 "Upgrades" still holds (a stage-1 export) | The stage-1 export imports → 204. The exposure has ecosystem plain and via [libz]. r1 and p1 repeat the stage-1 answers exactly. A new release → `requires []`. Floor (DECISIONS, Lead): as_of 2 → 422, 3 → 200 | **6/6 PASS** |
| S3-41 HR | §2 "up to 50 in flight", with `as_of` and `requires` | 50 at once (42 as_of reads and 8 day-12 scans): every read equals its single answer, the slowest within 1 s. 20 releases of api 3.0.0 at once (10 with requires, 10 without) → 1 × 201 and 19 × already_released. The `via` of (d4,L9) agrees with the record of the 201 | **3/3 PASS** |
| S3-42 | "The stage-1 and stage-2 requirements continue to apply" | Dashboard in Chromium (Playwright) at 1280×800 and 390×844, ops token, Open: it shows day 12 and both rows of `GET /exposures` (d2 L9, d3 L9), with no sideways scroll. The page is 800 px tall wide and 1098 px narrow. Pictures: `audit-g3/shots/dashboard-1280.png`, `dashboard-390.png`. Earlier stages' tests: not rerun in this audit (see the note below) | **2/2 PASS** |

### The two standing checks
1. **Oversized input refused within seconds, the rest never sent.** `POST /releases` declaring 50,000,000 bytes, `POST /deployments/d1/scans` declaring 3,000,000 and `POST /_test/import` declaring 600,000,000, each with 11 bytes sent. Each got `422` in under 0.01 s, and `/health` still answered 200 afterwards. This is the DECISIONS reading (422, not 413). **4/4 PASS.**
2. **Every record kind survives a restart, including the records kept only to recognise a repeated call.** S3-37 above covers 12 keyed kinds plus T's own records, the end-of-day history behind as_of 0..12, and the stage-2 floor (probe P3). **PASS.**

### Own probes (5 of 5 allowed)

| Probe | Aimed at | Steps | Result |
|---|---|---|---|
| P1 | unusual order | Read `/deployments/d3?as_of=12` (no scan yet), then scan d3 on day 12. The next `as_of=12` reads show it: last_scan_day 12, (d3,L9) open | PASS |
| P2 | step repeated | A keyed day-12 scan, then a day-13 release, then the same key replayed. Same answer, and the `as_of=12` reads are unchanged | PASS |
| P3 | interrupted | Stage-2 import, then hard kill and restart. The floor is kept: as_of 0/8 → 422, 9 → 200 | PASS |
| P4 | unusual order | Stage-2 import, then a stage-3 export, reset and import of that document. The floor is still 9 (conservative reading: the past before the stage-2 document is not known) | PASS |
| P5 | unusual order | Stage-2 import, then reset: `as_of=0` → 200 [] (the floor goes with the quarter) | PASS |

### Notes
- **S3-42, earlier stages' tests:** they were run on this same commit in the gate (`stage-3-gate-915336e.md` §3).
  - tests/stage-2: 127 run, 13 failed.
  - tests/stage-1: 177 run, 48 failed.
  - Each set has 0 failures for any other reason, and each count matches its DECISIONS line. The Spec Tester's 3d51318 gives the same names.
  - I did not rerun them here. They come back in the full gate on the final fix commit.
- **Source sizes:** `past.py` has 133 lines, `store.py` 102, `upgrade.py` 55 and `transfer.py` 42. `state.py` has 266 lines, near the 300-line mark but under it.
- **What this audit is not:** planted bugs PB4, PB5, PB6 and PB8 for group 3 had a dry run on af90960 (`stage-3-pb-dry-g3.md`, 356a99b). Their run on the final commit is step three. The Spec Tester's driver with my own seeds also belongs to the stage audit on the final commit.

## Result
**PASS on 915336e:**
- 120 of 120 checks: S3-28..42 (111), the oversized-input check (4) and 5 own probes (5).
- No failure to send to the Builder.
- No missing test to send to the Spec Tester from this audit. The planted-bug coverage for S3-30, 32, 37 and 39 was already shown in the dry run.
