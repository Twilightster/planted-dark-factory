# Stage 4 early audit, group 2 (S4-16..S4-24) on bc38613 (code 859b5d2): CLEAN

**Asked:** Lead f1b29c55. **Scope:** RULES S4-16..S4-24; DECISIONS G2 choices 1–5 (f648f6b); rulings R4-a..g (ca919a3). The Lead also named two cases with no Builder test: a late scan with a yank or freeze in between, and `via` on a past day after a late scan.
**Clone:** fresh, `%TEMP%\rev-c10-s4-g2-bc38613`, HEAD bc38613. Service from source (`python -m app`) on ports 18584/18585, fresh DATA_DIR, stopped by PID.
**Raw output:** `reviews/stage-4-raw/audit-g2/`: `s4_g2_probe.py`, `probe.txt` (final run), `probe-try1.txt`, `tests-s4-8db279b-test03*.txt`.

## My probe: 37 PASS, 0 FAIL
Fleet G, libz 1.0.0/1.1.0/1.2.0 released on day 0. The group 2 values are read directly. `accepted_until` and the acceptance step V9 (group 3) are left out.
- **S4-16..S4-19:** every value RULES gives, including the severity chain 30/40/70/90 → fix_by 183/93/33/10 and risk 90. Past days keep the severity of that day: as_of 11 still gives fix_by 33.
- **S4-20, S4-22, S4-23 on Timeline V (steps 1–8):** all values match:
  - as_of 5/6/7/9/13 and the four summaries;
  - d1 now and at as_of 5/6/9/10;
  - the 200 body of the late scan, which is d1 as it is now (R4-a);
  - d3 never scanned, then a late scan;
  - d4 scanned on days 16, 4, 9 → last_scan_day 16 after each.
- **S4-21:** scan day 6 → 200; day 5 → 409 stale_time, and as_of 5 shows packages [] with last null. Day 19 → 409 stale_time for 10 request kinds: release, advisory, flag, amendment, withdrawal, change, token, plan, yank, freeze. The acceptance is left out (group 3). The summary day stays 20.
- **S4-24:** the summary day stays 20; 9.9.9 → 409 unknown_release; a package listed twice → 422; feed-tok → 403. The replay gives the same 200; reusing the key with another body → 409 reuse. An in-time key replayed after it went stale → the first 200.
- **U1a, yank in between:** libz 1.1.0 yanked on day 8. Late scans of day 6 naming 1.1.0 and 1.0.0 → 200. as_of 6 has (d3,A1) opened 6 and no (d2,A1). The plan on day 10 upgrades nothing to 1.1.0: d1 and d3 go to 1.2.0.
- **U1b, freeze in between:** d1 is frozen 9..12 (set on day 8). A late scan of day 7 [1.0.0] → d1 runs 1.0.0 now and (d1,A1) opens on day 7. The plan on day 10 has no d1 upgrade. The plan on day 13 upgrades d1 to 1.2.0.
- **U2, `via` on a past day:** the late scan of day 6 reports libz alone → via ["libz"] at as_of 6 and 9, and ["app"] at as_of 5, as_of 10 and now. opened_day stays 3 throughout.
- **Own probes:**
  - P-d: two late scans of the same deployment and day sent in parallel. Both 200; as_of 6 shows one of them; "now" is unchanged.
  - P-e: the highest day is set by a plan (not a scan). Scan day 6 → 200; day 5 → 409 stale_time.
- **Seat checks:**
  - (a) a scan declaring 50 MB and sending 1 byte → 422 in 0.00 s.
  - (b) after a hard kill on V plus the late scans, these are identical: exposures now and past, deployments now and past, summaries.

**First try** (`probe-try1.txt`, 2 FAILs): both were my own expectations being too narrow.
- U1b: I expected 1.1.0, but the version a plan picks is the policy's choice, and 1.2.0 is also outside A1.
- Seat (a): I left 422 out of the accepted codes, though the g1 probe accepted it.
I widened both and ran again on a fresh folder. No product code was involved.

## Spec Tester's test_03 (8db279b) against bc38613
Ran 9, 8 failures. S4-24 passes. Every failure is group 3:
- S4-16..S4-19 fail only on the missing `accepted_until`;
- S4-20, S4-22 and S4-23 stop at step V9 (`POST /acceptances` → 404);
- S4-21 fails only on the "an acceptance" subtest (404).
No group 2 value differs.

## Results
- **To the Builder:** no group 2 findings.
- **To the Spec Tester:** no test covers U1a (a yank between a late scan's day and now), U1b (a freeze in between, and a plan inside and after it) or U2 (`via` on past days after a late scan). test_03 uses yank and freeze only as stale_time requests.
- **Size:** state.py is 283 lines; policy_common.py is 295. No file is over 300.

## Addendum: Spec Tester test_09 (0fb5af1) for U1a, U1b, U2
- On bc38613: 4 run, 3 fail, only on the missing `accepted_until` (group 3); the flag test passes. Raw: `tests-s4-0fb5af1-test09*.txt`.
- On 0fb5af1 (group 3 slice 1 included), fresh clone: 4 run, OK under the default policy and under PLAN_POLICY=baseline. Raw: `tests-s4-test09-on-0fb5af1-*.txt`.
- U1a, U1b and U2 are now covered.
