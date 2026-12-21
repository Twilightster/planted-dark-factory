# Stage 4 early audit, group 1 (S4-01..S4-15) on 34c9d3a: CLEAN

**Asked:** Lead 4b88490b. **Scope:** PLAN done-when lines 2–3; RULES S4-01..S4-15; rulings R4-a..g (ca919a3).
**Clone:** fresh, `%TEMP%\rev-c10-s4-g1-34c9d3a`, HEAD 34c9d3a. I started the service from source (`python -m app`) on port 18583 with a fresh DATA_DIR, and stopped it by PID.
**Raw output:** `reviews/stage-4-raw/audit-g1/`: `s4_g1_probe.py`, `probe.txt`, and `tests-s4-c28cb03*.txt`.

## My probe: 48 PASS, 4 FAIL, and all 4 FAILs are outside group 1
`probe.txt` covers every row S4-01..S4-15 with the inputs and values RULES gives, plus extra inputs:
- withdrawal `day` given as `true` or `14.0`;
- `since` given as `false` or `24.0`.

**The 4 FAILs** (S4-06 ×2, S4-08, S4-15) match every expected value except one: the exposure rows have no `accepted_until` field. That field is done-when line 8, which is group 3 and not built yet. It is not a group 1 fault.

**Not judged here** (group 3, printed as INFO):
- the S4-11 acceptance: 404, because there is no path yet;
- the S4-15 `known=29` read.

**Own probes, all PASS:**
- **P-a:** one Idempotency-Key with two different amendment bodies, sent in parallel. Result: one 200 and one `409 idempotency_key_reuse`, and the record holds the winner's values.
- **P-b:** an amendment and a withdrawal racing on the same day. Both end consistent.
- **P-c:** publication, scan and a closing amendment all on day 3. Result: `[]` now, and `[]` at `as_of=3`.

**Seat checks, all PASS:**
- (a) A request declaring a 50 MB body and sending 1 byte is refused within 5 s.
- (b) After a hard kill, these are identical to before:
  - the amended, withdrawn and `since`-flagged advisory records;
  - exposures now and at `as_of`;
  - the summary.
- (b) After the kill, the replayed keys still return their first answers: the amendment, withdrawal and flag 200s, and a `409 before_publication`. Reusing the amendment's key with another body gives `409 idempotency_key_reuse`.

**First try:** the first run (`probe-try1-no-releases.txt`) did not release libz first, so its scans were refused with 409 unknown_release. That was my setup error, not a product fault. I fixed it the way RULES sets up its rows (libz 1.0.0 and 1.1.0 released on day 0) and ran again.

## Spec Tester's tests/stage-4 at c28cb03, run against 34c9d3a
**Result:** Ran 11 tests, 5 failures:
- S4-06
- S4-08
- S4-09
- S4-10
- S4-11

**Cause:** each failure is the same row difference, the missing `accepted_until` (group 3). The tests assert it on the exposure rows they read along the way. No group 1 value differs.

## Results
- **To the Builder:** no group 1 findings.
- **To the Spec Tester:** rows S4-12 to S4-15 (`since`) have no test yet. Slice 1 covers S4-01..S4-11.
- **Size note:** `stage-4/app/state.py` is 302 lines, just over 300.
- **Planted bugs:** RULES.md now names its 8 PB rows (S4-10, S4-18, S4-19, S4-21, S4-22, S4-26, S4-32, S4-40). For the full stage I will plant on those rows. My prep PB1 = S4-21, PB2 = S4-22, PB4 = S4-26 and PB5 = S4-40 already match; the other four move to S4-10, S4-18, S4-19 and S4-32.
