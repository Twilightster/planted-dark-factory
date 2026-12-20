# Spec Tester — notes and state

Read this first in a fresh session, then the room and `git log`.

## Stage 1 — state

Tests are complete for stage 1 and committed. Reference model and driver: not started; they
are written only when the Lead sends that message.

| piece | commit | tests |
|---|---|---|
| RULES.md rows S1-01..S1-69, HR and PB marks, first readings in DECISIONS.md | e3ecc6d | |
| group 1: helper `api.py`, health, reset, callers, tokens, days, keys | 0ef4ed2 | 35 |
| group 2: releases, advisories, exploited, versions, ranges, names, ids; `local.py` | f802bd8 | 28 |
| group 3: scans, deployment record, changes | 2278252 | 17 |
| group 4: exposures, listing, limit, after | d57e628 | 30 |
| group 5: plans, summary | 6cd0e9d | 23 |
| group 6: check order, keys on the seven POSTs, unnamed routes, parallel | 09b2ca5 | 29 |
| group 7: restart with a hard kill, export/import | a42ab7f | 7 |
| TEST_PLAN.md, `make_plan.py`, readings of groups 4-7, this file | see `git log` | |

Last full run: 169 tests, all pass, against Builder commit d37ac7a (snapshot, not the
working tree).

## How to run

- Against a running service:
  `BASE_URL=http://127.0.0.1:<port> python -m unittest discover -s tests/stage-1`
- Start the service from source on a free port with a fresh data folder, run, stop it:
  `python tests/stage-1/local.py [--src stage-1] [--pattern "test_04*.py"] [--limit 240] [--out <file>]`
- The restart tests in `test_07` start their own service from `SERVICE_SRC` (default
  `stage-1` at the top of the repo); `local.py` sets it to `--src`.
- Rule-to-test list: `python tests/stage-1/make_plan.py` rewrites TEST_PLAN.md and prints
  the rules no test names.

## How I work here

- I run against a snapshot of a Builder commit, never the shared working tree:
  a new folder `../st-work/src-<hash>` filled by `git archive <hash> stage-1 | tar -x -C ...`.
  Run output goes to `../st-work/run*.txt`.
- I add my own files by their path and commit with `git -c user.name="Spec Tester" commit ... -- <paths>`.
- Every test names its RULES.md rows in a comment on its `def` line; TEST_PLAN.md is made from that.
- Expected values are worked out twice from the spec text before the commit.

## Open points

- Plans: an exact plan is asserted only where the rules leave one plan possible
  (DECISIONS.md). A test that grades how good a plan is belongs to the simulator, not here.
- No test at the full data volume of §2 (300 deployments, 600 advisories, 3,000 releases)
  for the 1 s limit; the parallel tests use 50 requests on a small fleet. A candidate for
  the model driver or a later slice if the Lead wants it.
- Readings the Lead has not ruled on are listed in DECISIONS.md under "(Spec Tester)".
