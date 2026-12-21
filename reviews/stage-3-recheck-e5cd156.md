# Stage 3 — recheck of the final improved version e5cd156 (Spec Tester, 21 Dec)

**Work in progress.** Version: e5cd156, default policy `bundle`. Checked in a frozen copy outside
the repo (`git archive e5cd156 stage-3 stage-2 stage-1` into `../st-work/src3-e5cd156`), never in
the working tree. Six runs at once at most (`--jobs 6`), one heavy run at a time; before each one
the machine's Python processes were listed and no other checker was running. Raw outputs:
`../st-work/cand-e5cd156-default-loss`, `../st-work/cand-e5cd156-default-tj`,
`../st-work/judge23-e5cd156`.

## Done so far (default policy)

`python tools/check_candidate.py --src ../st-work/src3-e5cd156/stage-3 --seeds 1-3 --jobs 6 --parts <part>`

| part | default policy (`bundle`) |
|---|---|
| 1 tests/stage-3 (`local.py`) | PASS, 127 of 127; and 127 of 127 under baseline |
| 2 judge, full quarters, seed 1 | PASS, 3 quarters, 90 of 90 days each, 270 plans, 0 breaches |
| 2b judge, 12 small quarters | PASS, 405 plans, 359 below their slots, 0 breaches |
| 3 loss, world 3, seeds 1-3 | PASS, 9 of 9 quarters played out, 0 broke, total 893517052, slowest answer 0.363 s |
| judge, full quarters, seeds 2 and 3 | 6 of 6 played to day 90, 540 plans, 0 breaches, slowest answer 0.357 s |

All 9 default quarters played to their last day under the judge: 810 plans, 0 breaches, 0
searches cut off, 0 calls where the judge's model and the service parted.

## Left

- The same check with `--policy baseline`.
- Loss ratio per profile and total against the baseline of this version.
- Seed 1 a second time, spread of the loss per profile.
- drive_s3 against tools/model_s3.py.
