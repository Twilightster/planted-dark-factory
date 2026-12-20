# Stage 1 recheck of the timing repair, fc05056: PASS

Scope: `git diff 40eb0ac fc05056 -- stage-1`. The diff touches:
- policy_common.py: the clock is read for every scored pair.
- policy_ahead.py: span() uses a closed form.
- exposures.py and state.py: GET /summary keeps its figures.
- tests and STATE.md.

Runs were made from a fresh clone at fc05056, with the service started from source. Before each run I checked that no process was listening on my port. Raw output is in `stage-1-raw/recheck-fc05056/` and `stage-1-raw/summary-cache-fc05056.out`.

## 1. Clock finding 1, and whether a plan made inside the time is unchanged: PASS

- **Code read.** `choose()` now calls `clock.expired()` for every pair that passes `closable()`, so a pair that cannot be closed no longer hides the check. While the clock has not run out, the scoring path is the same as before, so the plan is the same.
- **span() closed form.** It is used only when no day in the span changes the ×10, which happens in two cases: the advisory is already exploited, or it is not exploited and the chance is 0. The sum is then `base × (in_time + 5 × (days − in_time))` with `in_time = clamp(due − day + 1, 0, days)`. That equals the loop: days t ≤ due count ×1, later days ×5. Any other case still walks the loop.
- **Measured.** loss.py with PLAN_POLICY unset gives the same loss as at 40eb0ac:
  - seed 71 at the default size: **33,932,442** at both commits
  - seed 109 at the largest size: **84,057,043** at both commits
  - 0 broken in all four quarters.
- **Driver.** `drive_s1 --policy unset`, seed 8831: 10 sequences, 1,200 steps, with hard restarts, **0 differences** (rules 3 and 4, and summaries against the model). `--policy baseline`, seed 8832: 8 sequences, 960 steps, **0 differences** from §14.
- **Not done in this repair.** pairs() and options() still run before the clock is first read, as the Builder states. The measured times below show that this costs no answer time beyond the limit.

## Answer time at the full §2 volume (replaces my withdrawn 0.643 s probe)

I ran `tools/time_plans_s1.py --src <clone>/stage-1` with the default policy, two runs one after the other, and nothing else of mine running. The volume was 54,000 open exposures with 50 requests in flight per round.

| Run | Slowest POST /plans | Slowest of all requests |
|---|---|---|
| 1 | 0.482 s | **0.506 s** |
| 2 | 0.397 s | 0.500 s |

The worst answer was 0.506 s. That is under 0.8 s (four fifths of the 1 s limit), so it does not send the build back.

## 2. GET /summary keeps its figures: PASS

**Code read.** The kept copy is keyed on `(state.figures, state.day)`:
- `figures` counts up in `_settle`, on every open and every close. That covers scans and publications, since both open or close only through `_settle`.
- It also counts up in `_op_exploited` and on a criticality change.
- The day is part of the key, so a new day alone recomputes overdue and exploited.
- reset, import and restart each build a new State, so figures and the kept copy start empty.
- Severity never changes after publication. A windows-only change does not touch the figures.
- The kept dict is copied on the way out, so a caller cannot change it.

**Probe:** `summary_cache_probe.py`, 16 checks, all PASS. Each step read the summary first, so that a kept copy existed, then made one change, then compared the summary with §11 figures worked out by the probe. The changes were:
- a publication opening two exposures
- an exploited mark
- a criticality change
- a windows-only change
- a scan closing one exposure, then a scan opening it again
- a day equal to fix_by, where nothing is overdue
- a new day alone, which makes one exposure overdue (×5)
- a refused write at a higher day, which leaves the day unchanged
- a hard restart
- export, reset and import
- a publication after the import

The driver's summaries also matched the model across hard restarts (above).

Product faults: none.
