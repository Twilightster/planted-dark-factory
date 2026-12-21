# Stage 3 — recheck of the final improved version e5cd156 (Spec Tester, 21 Dec)

Version: e5cd156, default policy `bundle`. Checked in a frozen copy outside the repo
(`git archive e5cd156 stage-3 stage-2 stage-1` into `../st-work/src3-e5cd156`), never in the
working tree. Six runs at once at most (`--jobs 6`), one heavy run at a time; before the runs
the machine's Python processes were listed and no other checker was running, and none was
after the last. Tools as at 1bca4be. Raw outputs: `../st-work/cand-e5cd156-default-loss`,
`-default-tj`, `-baseline-loss`, `-baseline-tj`, `../st-work/judge23-e5cd156`,
`../st-work/twice-e5cd156`.

## Verdict

Every part passes. The quarter that broke on f1d17c5 (shared seed 2) plays out; no answer took
longer than 0.363 s. All 9 default quarters are lawful to their last day. The loss is 0.3874
of the starting policy's. The plans still depend on the clock: two runs of seed 1 differ in
loss by 0.05 % to 0.34 %; the Lead accepted the clock (DECISIONS, "S3 improvement hand-in
e5cd156").

## 1. Each part

`python tools/check_candidate.py --src ../st-work/src3-e5cd156/stage-3 --seeds 1-3 --jobs 6 --parts <loss | tests,judge> [--policy baseline]`,
four commands, each exit 0.

| part | default policy (`bundle`) | `--policy baseline` |
|---|---|---|
| 1 tests/stage-3 (`local.py`) | PASS, 127 of 127; and 127 of 127 under baseline | PASS, 127 of 127 |
| 2 judge, full quarters, seed 1 | PASS, 3 quarters, 90 of 90 days each, 270 plans, 0 breaches | PASS, 3 quarters, 90 of 90 days each, 270 plans, 0 breaches |
| 2b judge, 12 small quarters | PASS, 405 plans, 359 below their slots, 0 breaches | PASS, 405 plans, 353 below their slots, 0 breaches |
| 3 loss, world 3, seeds 1-3 | PASS, 9 of 9 played out, 0 broke, total 893517052, slowest answer 0.363 s | PASS, 9 of 9, total 2306178349, every quarter equal to the bc92c2b figure, slowest 0.225 s |

Full quarters of seeds 2 and 3 under the judge, default policy, six at once
(`tools/judge_w3.py --src … --profile P --seed S`):

| profile | seed | days | plans | below their slots | breaches | slowest answer |
|---|---|---|---|---|---|---|
| standard | 2 | 90 of 90 | 90 | 1 | 0 | 0.357 s |
| standard | 3 | 90 of 90 | 90 | 0 | 0 | 0.203 s |
| shared | 2 | 90 of 90 | 90 | 4 | 0 | 0.336 s |
| shared | 3 | 90 of 90 | 90 | 8 | 0 | 0.284 s |
| staggered | 2 | 90 of 90 | 90 | 0 | 0 | 0.324 s |
| staggered | 3 | 90 of 90 | 90 | 0 | 0 | 0.209 s |

**All 9 default quarters played to their last day under the judge: 810 plans, 0 breaches**, 0
searches cut off, 0 calls where the judge's model and the service parted.

## 2. Loss, default against baseline

The baseline of this version gives exactly the starting policy's figures, so one column serves.

| profile | seed | default | baseline | ratio |
|---|---|---|---|---|
| standard | 1 | 108768040 | 226395759 | 0.4804 |
| standard | 2 | 106030022 | 188795925 | 0.5616 |
| standard | 3 | 62941667 | 152185874 | 0.4136 |
| shared | 1 | 127794076 | 323625810 | 0.3949 |
| shared | 2 | 118828964 | 317930990 | 0.3738 |
| shared | 3 | 79366791 | 249145729 | 0.3186 |
| staggered | 1 | 113300077 | 316092810 | 0.3584 |
| staggered | 2 | 107237584 | 302201889 | 0.3549 |
| staggered | 3 | 69249831 | 229803563 | 0.3013 |
| standard | all | 277739729 | 567377558 | **0.4895** |
| shared | all | 325989831 | 890702529 | **0.3660** |
| staggered | all | 289787492 | 848098262 | **0.3417** |
| total | 9 quarters | 893517052 | 2306178349 | **0.3874** |

The Builder's hand-in says 0.3877 on the same seeds; f1d17c5 under my heavier load had 0.4213
on 8 quarters.

## 3. Seed 1 twice (default policy)

Run a is the checker's loss run (six at once); run b is `tools/loss.py --world 3 --profile P
--seeds 1` again, the three profiles side by side with the two driver runs (five at once).

| profile | run a | run b | b - a | spread |
|---|---|---|---|---|
| standard | 108768040 | 108821437 | +53397 | 0.049 % |
| shared | 127794076 | 127403152 | -390924 | 0.307 % |
| staggered | 113300077 | 113680882 | +380805 | 0.336 % |
| sum | 349862193 | 349905471 | +43278 | 0.012 % |

Both runs of each quarter played out; slowest answer in run b 0.348 s. The loss is not one
number, so the plans still differ from run to run, but the spread is far below the gap to the
starting policy. I did not compare the plans themselves this time.

## 4. drive_s3 against tools/model_s3.py

`python tools/drive_s3.py --src <copy>/stage-3 --src1 <copy>/stage-1 --src2 <copy>/stage-2 --seed N --sequences 16 --policy P`,
as_of sent, stage-1 and stage-2 takeovers, 1920 steps each.

| policy | seeds | plans compared with | sequences with a difference |
|---|---|---|---|
| default (`--policy unset`) | 1700-1715 | rules 3 and 4 as stage 3 writes them | 0 of 16 |
| baseline | 1500-1515 | the starting policy of stage 3 | 0 of 16 |

**Differences: 0.**

## Not done

- No timing beyond the slowest answer the tools print; the Reviewer measured that (70965f8).
- The plans of the two seed-1 runs were not compared list by list, only their loss.
- Seeds beyond 1-3.
