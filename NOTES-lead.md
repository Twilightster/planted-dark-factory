Stages in job: 4. Finished: 1 (verdict 9363742), 2 (verdict 6c5820c). Current: stage 3.

# Lead notes
- Run started 2026-12-20. Seats: builder-c10, spec-tester-c10, reviewer-c10, timekeeper (watch program).
- Gate command (from kickoff folder): .venv\Scripts\python.exe -m harness run --track exposure --repo C:\Users\HP\Desktop\df26\c10\result-c10 --stage N --out C:\Users\HP\Desktop\df26\c10\checks-c10\<new>
- Stage 1 files seats may open: challenges/exposure/spec/stage-1.md, challenges/exposure/test/world_1.py, test/stage_1/, test/held.py, conftest.py, fixtures.py.

## Log
- Stage 1 kickoff: spec posted in 2 parts; Builder group 1, Spec Tester RULES+tests, Reviewer audit list + planted-bug prep.
- Group 1 accepted (8cba852). Group 2 sent to Builder. Spec Tester RULES rows e3ecc6d (69 rows); PB set reconciled to Reviewer list (S1-48,15,02,13,09/62,56,22,50). Rulings 7be96e7.
- Group 2 accepted (c31e558,984e459), examples compared: no differences. Group 3 sent (exposures, list, summary, plans baseline behind PLAN_POLICY, export/import, concurrency) + baseline loss run.
- Group 3 accepted (f325d21,d37ac7a,e8f3fe7,c22343c). Baseline loss seeds 1-3 = 222,951,335 (71,929,400 / 71,666,129 / 79,355,806). Gate sent to Reviewer on c22343c+tests a7c3ef1 (out s1-01). Builder started improvement in new files only. Spec Tester on model (97bd197) + driver.
- Gate PASS on c22343c (06ad553): harness stage 1 pass, stage 2 fail, claimed 1; 174/174 team tests; container kill/restart ok. Rule audit sent to Reviewer. Builder may now wire improved policy.

- 20:02 Audit PASS 7b84be6 (28 rules, 216 checks, 5 probes; A27 stalled body has no team test). Driver e100b1a: 0 product differences (baseline seeds 1-20; gain policy rules 3/4). Driver blind to the weight tie-break. Builder way 1 'gain' at bb86503: 121,233,228 vs baseline 222,951,335.
- 20:04 Sent: Reviewer PB1-PB4 on c22343c. Spec Tester: A27 team test + re-run 174 on HEAD + tie-break sensitivity in driver. Builder: improvement box running (ends ~21:20).
- 20:22 PB1-4 recorded (c26ddcd). PB5-8 sent to Reviewer. Spec Tester items done (a672b07, f7d526d, 778b868); its earlier 'gain' runs were baseline (policy_boot); next: tests + driver + plan timing against Builder HEAD via python -m app. Builder best so far 104,590,735 (7b57831).
- 20:37 Spec Tester HEAD checks accepted (176/176 x7 policies, driver 0 diff, plan 0.677 s). Builder told to keep plan <= ~0.5 s. Spec Tester: PBs for HR S1-24/47/59. Reviewer: PB6 unobservable probe (ca99f96), PB7/8 running.
- 20:47 Policy audit PASS 3b9a48f (default odds committed; heavy probe 0.643 s > 0.5 target, clock weakness sent to Builder). HR PBs S1-24/47/59 caught (ac66e72). PB6 observable at full volume, new test_4b fails 3/3 on PB6 copy. RULES: 68 done, S1-56 waits for Reviewer recheck. Next: Reviewer PB6 recheck; Spec Tester one-command check runner; measuring after Builder hand-in (~21:20).
- 20:51 All 69 RULES rows done (faabb4c). Builder hand-in 40eb0ac (default ahead): seeds 1-3 103,329,452 vs 222,951,335; unseen 4-6 default 85,289,736 vs 195,935,928. Sent: Reviewer step 4 measure both on fresh seeds; Builder clock repair + time_plans_s1; Spec Tester check_s1.py. Then verdict on final commit.
- 21:05 Measured both (db9fb76, at 40eb0ac): ahead 187,262,529 vs baseline 419,396,677 (seeds 71,83,97 default + 109 largest; -55.3 %), 0 broken, slowest 0.061 s. Reviewer withdrew its PB6 race probes and the 0.643 s probe (stray old servers on its port). Builder timing repair fc05056: slowest plan 0.328/0.404 s. Open: Spec Tester check_s1 on fc05056; Reviewer recheck fc05056; then verdict.
- 21:12 Recheck fc05056 PASS (67bf010). Spec Tester check_s1 on fc05056 PASS (6e59d75, plan 0.414 s). Verdict step sent to Reviewer on HEAD 90a0d3c (stage-1 = fc05056, 37 tracked files). On PASS: open stage-2.md + world_2.py, stage-2 copy, handoff.
- 21:17 STAGE 1 PASS (9363742 on 90a0d3c). Opened spec/stage-2.md. Stage 2 done-when in PLAN.md. Handoff: spec in 2 parts to Builder/Spec Tester/Reviewer.

- 21:17 stage 2 text sent in 2 parts (6e7d2041 + reply on 64f06572); pieces: Builder copy (done eb5f667) + group 1 ecosystems/versions; Spec Tester done-when lines (05c5367b) -> RULES S2 + tests; Reviewer prep + world_2 loss tool.
- 21:20 Reviewer prep 5d04944 + loss --world 2 72627b7 accepted. Next for Reviewer: a starting harness check on eb5f667. DECISIONS: wren numeric > alphanumeric, read literally.
- 21:22 Spec Tester RULES S2-01..49 (686205f) in; ruled R2-a..d.
- 21:29 Builder group 1 done (435bb82, cdbd7d8, 78f6e2a); S2-01..21 examples agree. Group 2 sent to Builder. 48 stage-1 tests stop at the ecosystem field; Spec Tester asked for a tolerant rerun.
- 21:41 Builder group 2 done (aa6e037, a8183c6, f1c81bd); examples agree, R2-e on summary day. world_2 seed 1 default 39,858,334 vs baseline 86,292,676 (Builder, before improvement). Group 3 sent.
- 22:00 Builder group 3 done (4503117, ad7e5f9, fdb6970); Spec Tester TEST_PLAN + 48 S1 cases (ff2506b). Timing outlier 3.66 s (baseline, under load) -> Builder timing piece before the gate; Spec Tester gets model+driver world_2.
- 22:20 Builder timing done (550f015, 61a49fd, 31085ad): accept thread starved; WORKERS=64, switch 0.5 ms; slowest 0.62 s; 69 own, 125 tests/stage-2 0 failed. Plan-outside-lock declined (DECISIONS). Spec Tester driver f654a39 (baseline 960 steps, no diff), Reviewer dash dry slice 1 12967f6. Gate sent to Reviewer on 31085ad (51 files).
- 22:26 Spec Tester model+driver done (b82a518, f654a39, 295c6cf, 42b22dd, 8096012): baseline 38 seq / default 30 seq, 0 differences, 4 wrong models caught; ran on 61a49fd code -> rerun on 31085ad + gaps (parallel two writings, bad ecosystem + bad query) sent. Reviewer dash dry run 5/5 caught (0e2ccf4); gate running on 6fdcaa3.
- 22:37 Stage 2 GATE PASS (9a7aae4, 1171fe9): harness stage 1 pass, stage 2 pass, stage 3 fail, claimed 2; 125 both policies; container net-off 118 + restart BAD 0. Sent: Builder improvement step (90 min, >=3 ways, world_2), Reviewer rule audit on 1171fe9 (frozen clone).
- 22:53 Stage 2 rule audit PASS (77b4efa; slices dab14ad c26c261 8cd2ffb d99b5bc): 616 checks + 5,400 driver steps, 0 failures, 12 HR rows sound. PB step 1 (S2-08, 14, 18, 21) sent to Reviewer on frozen bb5ff0d. Builder improvement: way 1 "group" 109.5M vs default 122.3M (82a1e93, WIP).
- 23:12 PB 1-4 done (2a814fa, e3886f4): team 4/4, shipped 2/4 (S2-08, S2-21). RULES rows filled. PB 5-8 sent. Builder default now "ride" (0d96aad), finishing checks.
- 23:20 Builder improvement DONE 4ee3e91: kept "ride" (seeds 1-5: 108.47M vs old default 122.32M vs starting 293.80M; ways group/wager/guard/freeze look-ahead measured; unseen 6-8 ride 200.4M vs group 204.2M); 127/127 both policies, 77 own, container OK, slowest 0.549 s. PLAN_RIDE=full kept (DECISIONS). Spec Tester: 7 test_02 tests too strict for default policy -> baseline-only or rule-judged. Reviewer PB 7-8 running; then measure both versions.
- 23:23 PB 5-8 done (0a9b875, 565fe2a): stage 2 PB total planted 8, shipped caught 3, team caught 8, unobservable 0. RULES filled. Measure step sent to Reviewer on 8e7cc76 (stage-2 = 4ee3e91).
- 23:39 Measure PASS (ad708d3): default 8 seeds ride 164,699,560 / ahead 187,812,177 / baseline 445,917,089; largest 4 seeds ride 226,971,495 / ahead 260,706,420 / baseline 663,769,392; 0/36 broken; slowest 0.535 s. Verdict step sent.
- 23:58 Stage 2 VERDICT PASS 6c5820c on 1e0bd11 (stage-2 = 4ee3e91): harness 1/2 pass claimed 2; 127 both; container 120 + restart BAD 0; PB planted 8, shipped 3, team 8, unobservable 0; loss ride 164.7M / ahead 187.8M / baseline 445.9M (8 seeds default). Stage 3 spec opened; text sent to all three seats.
- 00:05 Reviewer stage-3 prep 2cc1956 (C1-C28, 8 bugs, loss.py --world 3 profiles standard/shared/staggered); start check sent. Builder copy d006b6b + group 1 f3fadbb (86 own; 16 S2 tests meet requires/via); choices accepted. Group 2 sent.
