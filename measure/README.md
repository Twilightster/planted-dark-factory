# measure/ — our own measurement after the run

This is not the organizers' score. It is how we compared our runs with each other, and it is
here so that the figures in `FACTORY.md` can be checked.

## Method

- Each stage folder's service was started from source (`python -m app` in `stage-N`) with no
  setting of its own, in a Linux sandbox with two cores, outside the machine the factory ran
  on. Stages 1 to 3 were measured while the run was still going, from `git archive` of the
  closed stage folder; stage 4 from the folder as handed in (`48d27ea`, unchanged to the end).
- It was played against that stage's simulator from the kit (`world_N.py`) with seeds no seat
  had used: 9101, 9202 and 9303. From stage 3 on, each seed uses a different profile in the
  simulator's order; stage 4 gets a fourth quarter, seed 9404, for its fourth profile.
- After each quarter the simulator's own `audit` ran. A broken rule or a late answer would
  have scored that quarter zero.
- A quarter's score is the kit's `held.quarter_score`: 100 × (starting loss − loss) / starting
  loss. The starting loss comes from `baseline.jsonl`: the same quarters played against a
  build that follows the spec's starting policy exactly, measured on 16 December.
- A stage's figure is the mean of its quarters. The total weighs stage N by N tenths.

## Result

| Stage | Quarters (seed: score) | Mean |
|---|---|---|
| 1 | 9101: 56.7 · 9202: 50.6 · 9303: 55.0 | 54.1 |
| 2 | 9101: 76.0 · 9202: 54.0 · 9303: 67.7 | 65.9 |
| 3 | 9101 standard: 71.8 · 9202 shared: 63.0 · 9303 staggered: 65.9 | 66.9 |
| 4 | 9101 standard: 69.6 · 9202 shared: 60.2 · 9303 staggered: 63.3 · 9404 interrupted: 67.7 | 65.2 |
| **Weighted total** | | **64.7** |

No quarter broke a rule. The slowest answer in any quarter was 0.298 s against a limit of 1 s.

## A second seed for stages 3 and 4, paired with our earlier run

Three or four quarters are a small sample, so stages 3 and 4 were played on one more seed for
every profile. On the same quarters we also played the stage folders of our earlier run c8
(four Opus seats; not in this repository). The starting loss here is the submitted run's own
starting policy (`PLAN_POLICY=baseline`) on that quarter.

| Stage | Quarter | Submitted run | Run c8 |
|---|---|---|---|
| 3 | 9404 standard | 68.5 | 70.5 |
| 3 | 9404 shared | 75.1 | 72.2 |
| 3 | 9404 staggered | 77.5 | 74.2 |
| 4 | 9505 standard | 60.0 | 45.8 |
| 4 | 9505 shared | 61.5 | 47.6 |
| 4 | 9505 staggered | 64.5 | 51.3 |
| 4 | 9505 interrupted | 55.8 | 42.3 |

Mean of these quarters: stage 3 73.7 (run c8 72.3); stage 4 60.5 (run c8 46.8).

## What this does not show

- It has no ceiling and no scaling by the pass rate of the graded checks, both of which the
  organizers' score has.
- The service ran from source on a host, not in the container capped at 2 CPUs and 3 GiB.
  The planners of stages 3 and 4 stop improving when a clock runs out, so on a slower machine
  their plans get plainer and the loss rises. The seats' own answer times, measured on the
  factory's machine at the largest size, are in `reviews/`.
- Twenty quarters are a small sample: inside one stage the quarters differ by up to 22 points
  (stage 2: 54.0 to 76.0).

## Files

| File | What it is |
|---|---|
| `score.py` | The script as run (`score.py <stage> [policy]`). It holds paths of our sandbox |
| `score.jsonl` | The thirteen quarters of the result table: loss, slowest answer, number of calls, score |
| `paired.py`, `paired.jsonl` | The second-seed quarters, for the submitted run and for run c8 |
| `score-base.jsonl` | A check of the reference: the run's own starting-policy build (`PLAN_POLICY=baseline`) on seed 9101 gives exactly the reference loss in stages 1 and 2 |
| `baseline.jsonl` | The starting-policy losses used as the reference |
