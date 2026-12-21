# Reviewer: stage 4 step 5 on e0effbc (improvement step, default `sharp`)

**Asked:** Lead 92830af4.
**Folder:** a clean `git archive e0effbc`, outside the repo, at `%TEMP%\rev-c10-imp-s4-e0effbc`.
**Service:** run from source by `tools/loss.py --start` on my own ports 18592–18600, each with a fresh data folder. Each service was stopped by loss.py by its PID.
**Runs:** one at a time, through `measure.sh`. Each run started only when the heavy-run count read 0 (see `progress.txt`).
**Raw output:** `reviews/stage-4-raw/imp-e0effbc/`.

## 1. The planted-bug files are unchanged since 7c02c5f
The eight planted bugs sit in six files: `handlers/amend.py`, `late.py`, `exposures.py`, `moments.py`, `accepted.py` and `state.py`.
- `git diff 7c02c5f e0effbc` over these six files gives **0 lines** (`unchanged-check.txt`).
- What changed in stage-4: README, RUN, STATE, `planner.py`, `policy_ahead.py`, `policy_waived.py` (new), `trust.py` (new), `tests/test_s3_bundle.py`, and two new tests, `test_s4_trust.py` and `test_s4_waived.py`.
- Outside stage-4, only the Spec Tester's `tests/stage-4/test_10_acceptance_edges.py` was added. stage-1, stage-2 and stage-3 are unchanged.
- **This confirms the Lead's diff.**

## 2. Measured with the job's tool: world_4 via `tools/loss.py --world 4`, seeds 7–9, all four profiles
The two policies were `PLAN_POLICY=baseline` (the starting version) and unset (the default, `sharp`). The table is in `totals.txt`, worked out from the per-seed JSON files.

| profile | seed | baseline | unset (sharp) | share |
|---|---|---|---|---|
| standard | 7 | 251271324 | 112132190 | 0.446 |
| standard | 8 | 207396712 | 118293969 | 0.570 |
| standard | 9 | 231021495 | 85529826 | 0.370 |
| shared | 7 | 348252582 | 128407389 | 0.369 |
| shared | 8 | 293243405 | 124892583 | 0.426 |
| shared | 9 | 327670037 | 83472169 | 0.255 |
| staggered | 7 | 336711363 | 115221786 | 0.342 |
| staggered | 8 | 276812107 | 121788936 | 0.440 |
| staggered | 9 | 322061179 | 77691543 | 0.241 |
| interrupted | 7 | 362514364 | 141737342 | 0.391 |
| interrupted | 8 | 310026623 | 152222782 | 0.491 |
| interrupted | 9 | 343207243 | 106179159 | 0.309 |
| **total** | | **3610188434** | **1367569674** | **0.3788** |

- **Broken quarters:** 0 of 24. The tool reported no broken rule and no late answer.
- **Sharp against the starting version:** sharp is lower on every quarter. Over all 12 inputs its loss is 0.379 of baseline's.
- **Slowest answer at the default size:** baseline 0.323 s; sharp 0.394 s (standard, seed 8). Both are under 0.8 s, four fifths of the 1 s limit.
- **Seeds:** the Builder's notes at e0effbc name seeds 1–6 only. Seed 7, 8 or 9 appears 0 times.

## 3. Answer time: the largest shared quarter (seed 2), default policy, run to the end
Run by `tools/loss.py --world 4 --profile shared --seeds 2 --size largest`, started detached by `measure.sh` with a 2400 s limit, at 07:58:44. Nothing else of mine was running.

- **Result:** it ran to the end of the quarter, with loss 781231276 after 30226 calls, in a wall time of 402.2 s.
- **Slowest answer: 0.632 s.** That is under 0.8 s, four fifths of the 1 s limit.
- **Broken rule:** none. The tool reports 0 broken, and the end-of-quarter audit passed.
- **The Builder's run** stopped at day 155 by the Builder's own limit, after 16573 calls, with a slowest answer of 0.461 s up to that day. In this full run, the days after 155 raised the slowest answer to 0.632 s; it is still within the mark.
- **Raw output:** `largest-shared-2-unset.txt` and `.json`.

## Summary for the Lead
- **Planted-bug files:** unchanged since 7c02c5f.
- **world_4, seeds 7–9, 12 quarters each:** baseline 3610188434, sharp 1367569674, a share of 0.3788. Sharp is lower on every quarter, and none broke.
- **Answer time:** the slowest answer was 0.394 s at the default size and 0.632 s on the full largest shared quarter. No answer was over 0.8 s, and no rule was broken.
- **Still to do for the verdict:** the full gate on e0effbc (container built with the network off, every stage's tests, the harness, and a restart). After that comes the verdict file.
