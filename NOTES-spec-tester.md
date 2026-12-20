# Spec Tester — notes and state

Read this first in a fresh session, then the room and `git log`.

## Stage 1 — state

Tests are complete for stage 1 and committed (174 tests, groups 1-8). Reference model and
driver are committed in `tools/` (the Lead asked for that place, not `stage-1/model`).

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
| TEST_PLAN.md, `make_plan.py`, readings of groups 4-7, this file | 6e1a1f3 | |
| group 8: full §2 volume, 50 in flight within 1 s, reset/import within 10 s; the Lead's PB set in RULES.md | a7c3ef1 | 5 |
| reference model `tools/model_s1.py` (spec text only, §14 policy, rule 3/4 judge) | 97bd197 | |
| driver `tools/drive_s1.py` | c16ed41, 8521d79, then see `git log` | |

Last full run: 169 tests (groups 1-7), all pass, against Builder commit d37ac7a (snapshot,
not the working tree); group 8 passes against d37ac7a. Not yet re-run against c22343c.

Driver, first runs against the snapshot of c22343c: baseline, seeds 1-20, 2,400 steps, no
difference; `--policy gain` (rules 3 and 4 only), seeds 100-109, no difference. Two
differences on the way were driver faults (a retry of a key from a parallel batch whose
winner is the service's choice), fixed. With a fault planted in the model the driver finds:
fix_by band at 90, text order of versions, overdue on the deadline day, newest instead of
oldest closing version, day rising on a refusal. Not found within 10 sequences: the
tie-break after the weight (deployment_id, then advisory_id); that rule rests on its test.

## How to run

- Against a running service:
  `BASE_URL=http://127.0.0.1:<port> python -m unittest discover -s tests/stage-1`
- Start the service from source on a free port with a fresh data folder, run, stop it:
  `python tests/stage-1/local.py [--src stage-1] [--pattern "test_04*.py"] [--limit 240] [--out <file>]`
- The restart tests in `test_07` start their own service from `SERVICE_SRC` (default
  `stage-1` at the top of the repo); `local.py` sets it to `--src`.
- Rule-to-test list: `python tests/stage-1/make_plan.py` rewrites TEST_PLAN.md and prints
  the rules no test names.
- Model self-check: `python tools/model_s1.py`
- Driver against a running service started with PLAN_POLICY=baseline:
  `python tools/drive_s1.py --url http://127.0.0.1:<port> --seed 1 --sequences 20`
  (any other policy: add `--policy <name>`, plans are then checked against rules 3 and 4 only)
- Driver starting the service itself (free port, fresh data folder, restarts in the middle):
  `python tools/drive_s1.py --src stage-1 --seed 1 --sequences 20 [--steps 120] [--limit 240]`
  Exit 0 no difference, 1 differences, 3 time limit. Sequence k uses seed + k.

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
- The driver compares a refusal by its code and a success by its parsed JSON; plan
  upgrades are compared as a set (the text gives them no order). It leaves out what the
  text leaves open: unnamed methods, unknown paths without a token, a bad limit/after
  together with an unknown deployment_id.
- Readings the Lead has not ruled on are listed in DECISIONS.md under "(Spec Tester)".
