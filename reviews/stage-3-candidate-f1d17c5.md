# Stage 3 — independent check of the improvement candidate f1d17c5 (Spec Tester, 21 Dec)

Candidate: f1d17c5, default policy `bundle`. Checked in a frozen copy outside the repo
(`git archive f1d17c5 stage-3 stage-2 stage-1` into `../st-work/src3-f1d17c5`), never in the
working tree. Tools as at 1bca4be. Raw outputs: `../st-work/cand-f1d17c5-default`,
`../st-work/cand-f1d17c5-baseline`, `../st-work/twice-f1d17c5`, `../st-work/judge23-f1d17c5`.

## Verdict

Lawful and far below the starting policy, but **not ready as it stands**: under load one of nine
quarters broke on a plan that took over 1 s, and two runs of the same seed do not give the same
plans. Both come from the planner's clock.

## Each part

`python tools/check_candidate.py --src ../st-work/src3-f1d17c5/stage-3 --seeds 1-3 --parts tests,judge,loss [--policy baseline]`,
14 runs at once on 16 cores.

| part | default policy (`bundle`) | `--policy baseline` |
|---|---|---|
| 1 tests/stage-3 (`local.py`) | PASS, 127 of 127; and 127 of 127 under baseline | PASS, 127 of 127 |
| 2 judge, full quarters, seed 1 | PASS, 3 quarters, 270 plans, 0 breaches | PASS, 3 quarters, 270 plans, 0 breaches |
| 2b judge, 12 small quarters | PASS, 405 plans, 359 below their slots, 0 breaches | PASS, 405 plans, 353 below their slots, 0 breaches |
| 3 loss, world 3, seeds 1-3 | **FAIL: shared seed 2 broke on day 85, "POST /plans: no response within 1 s"**; the other 8 quarters 0.4213 of the starting policy | PASS, 2306178349, every quarter equal to the bc92c2b figure (the starting policy is unchanged) |
| checker exit | 1 | 0 |

## Loss, default against the starting policy

| profile | seed | default | starting policy | ratio |
|---|---|---|---|---|
| standard | 1 | 117719241 | 226395759 | 0.5200 |
| standard | 2 | 113501329 | 188795925 | 0.6012 |
| standard | 3 | 66742836 | 152185874 | 0.4386 |
| shared | 1 | 145830116 | 323625810 | 0.4506 |
| shared | 2 | broke on day 85 (alone later: 119334748) | 317930990 | (0.3753) |
| shared | 3 | 82578198 | 249145729 | 0.3314 |
| staggered | 1 | 127155000 | 316092810 | 0.4023 |
| staggered | 2 | 112906565 | 302201889 | 0.3736 |
| staggered | 3 | 71116535 | 229803563 | 0.3095 |
| standard | all | 297963406 | 567377558 | 0.5252 |
| shared | 1 and 3 | 228408314 | 572771539 | 0.3988 |
| shared | all, seed 2 from the rerun | 347743062 | 890702529 | 0.3904 |
| staggered | all | 311178100 | 848098262 | 0.3669 |
| total | 8 quarters | 837549820 | 1988247359 | 0.4213 |
| total | 9, seed 2 from the rerun | 956884568 | 2306178349 | 0.4149 |

The Builder's commit says 0.3872 on the same seeds. Mine is higher on a busier machine; I did
not measure why, but the plans depend on the clock (below), so the loss depends on the load.

## The quarter that broke

Shared seed 2 under the default policy, with 14 runs at once: on day 85 the plan did not answer
within the simulator's 1 s. Slowest answer in the other quarters of that run: 0.995 s (shared
seed 1). Replayed with 7 runs at once, the same quarter played to its end: loss 119334748,
slowest answer 0.588 s. On 234c93a the same check under the same load had 0.405 s at worst.
So the break follows the load, and the candidate's plan answers sit about 0.5 s nearer the
limit than before. Timing itself is the Reviewer's to measure.

## Quarters played to the end and lawful (default policy)

- Full quarters, seed 1: 3 profiles, each played three times (the check, then twice for the
  comparison below): 9 of 9 to the end, 810 plans, 0 breaches.
- Full quarters, seeds 2 and 3: judged with 20 runs at once, so slow that my own 210 s limit
  stopped five of the six on days 82 to 89; standard seed 3 played to the end. In all six: 519
  plans checked, 0 breaches. **Left open: these five to their last day.**
- Small quarters: 12 of 12 to the end, 0 breaches.
- Loss runs (not judged for the rules): 8 of 9 to the end.
- No breach of rules 3 and 4 or of an earlier plan rule in any plan checked: 1329 full-quarter
  plans and 405 small-quarter plans.

## Does a second run of seed 1 give the same plans? No.

`tools/judge_w3.py --plans` (1bca4be) writes every plan as answered; two runs of each profile
at seed 1, side by side, 7 runs at once.

| profile | plans | identical in both runs | first day that differs | upgrades, run a / run b |
|---|---|---|---|---|
| standard | 90 | 54 | 23 | 5097 / 5044 |
| shared | 90 | 44 | 37 | 5736 / 5715 |
| staggered | 90 | 45 | 38 | 5583 / 5569 |

After the first different plan the two fleets part, so later plans differ for that reason too;
the first day is the evidence. Both runs of every quarter are lawful. What follows from it: a
measured loss of this candidate is not one number, and a grader's machine gets its own plans.

## The load was not only mine

After the last run I listed the machine's Python processes: the Builder's own checker was
running on another candidate (`scratch-builder/cand-b6`, loss runs on seeds 4-6, about 18
processes). I do not know when it started, so "14 runs at once", "7 at once" and "20 at once"
above count my runs only; the real load was that or more. I ran at the full `--jobs 14`
without first looking whether the Builder was measuring, so my runs may have slowed the
Builder's figures as well. The break and the different plans stand as observed; how much
load it takes to produce them is not measured.

## Not done

- No timing beyond the slowest answer the tools print.
- Seeds 2 and 3 of the full quarters to their last day under the judge (see above).
- The two runs were not repeated on an idle machine, so I cannot say whether the plans also
  differ with nothing else running.
