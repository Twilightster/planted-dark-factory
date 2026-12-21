# STATE — stage 3 (Builder)

- Stage 3 handed over by the Lead at 23:51 on 20 Dec (text in the room, `spec/stage-3.md`).
- `stage-3/` is a plain copy of `stage-2/` at 4ee3e91 (tracked files only: no data, logs or caches).
- Group in hand: 2, "Plans" (rule 3's third sentence, the new rule 4) and "A starting policy".
- Done: the copy (d006b6b); group 1 (f3fadbb): `app/requires.py`, `requires` on the release, `via` on the exposure.
  Group 2, slice 1: `app/rule3.py` (may one more upgrade be added; the fewest upgrades of one deployment that
  close an exposure together), `app/policy_start.py` (the starting policy: walks, then sets; `settle` for every
  other way), `state.req_by`, `planner.baseline` and every way in `POLICIES` going through them.
  Group 2, slice 2 (30af77d): the set search and the walks made faster with every plan unchanged.
- Group 2 is finished: examples and figures in NOTES-builder.md ("Stage 3 — group 2", "plan answer times").
  Slowest plan with 50 in flight at full volume: standard 0.501 s, shared 0.335 s, staggered 0.343 s (slots 1000).
- Group in hand: 3, "Reading the past" and "Upgrades".
  Slice 1 (211cac4): `app/past.py` (`as_of` on `GET /exposures`, `GET /summary`, `GET /deployments/{id}`),
  scan history per deployment in the state (`scans`, each scan with what it changed), `state.closed_of`,
  `state.floor`, `app/upgrade.py` (stage-1 and stage-2 documents), export format `exposure-export/3`.
  Slice 2: `tests/test_s3_group3.py` (13 tests) with `tests/fixtures/stage2-export.json`, made by the stage-2
  service itself. Last result: `python -m unittest discover -s tests` in `stage-3/`, 109 tests, OK (00:51).
  Slice 3 (09a7a13): examples in NOTES-builder.md, eight DECISIONS lines, README section.
  Slice 4: the summary of an earlier day kept once worked out (`state.sums`); figures in NOTES-builder.md.
  `python tests/stage-3/local.py --src stage-3`: 115 run, OK (00:52). world_3, one seed per profile, default
  size and one largest: no broken rule, slowest answer 0.547 s. Reads of the past with 50 in flight at full
  volume: slowest 0.471 s.
  Checked after slice 4 (01:05 to 01:07): the past after a hard kill of `python -m app` (35 reads of days 0..6
  identical after the restart); image built with `--network none`, run with `--network none`, `as_of` reads
  inside it, again after `docker kill` and `docker start`; `python tests/stage-2/local.py --src stage-3`
  127 run, 16 failed, 4 skipped (the same 16, each on `requires` or `via`).
- Group 3 is reported to the Lead. Next: what the Lead hands over (test_05 of tests/stage-3 when it lands, the
  stage-ready report, then the improvement step on world_3).
- Last commit: see `git log -- stage-3`.
- Last test result: `cd stage-3 && python -m unittest discover -s tests` -> 109 passed, 0 failed (01:04, 21 Dec).
- `python tests/stage-2/local.py --src stage-3` (run once, 00:42): 127 run, 16 failed, 4 skipped; every failure is a
  whole-record comparison that now meets `requires` on a release or `via` on an exposure (stage 3 text:
  "The release record always shows `requires`", "Every exposure gains `via`"). Named to the Lead.

## Answer time of POST /plans under a burst (Reviewer's early notice, c9873f1) — fixed, recheck owed

- Found: a plan that waits behind 44 reads reaches the planning clock (half the answer time,
  counted from when the call came in); the finish after the clock is stage 3's completion for
  rules 3 and 4 (walks and sets), and that took as long as the starting policy itself: 0.33 s
  alone on day 156 at slots 1000, so wait + clock + finish went past 0.8 s.
- Slice 1 (this commit): rule 3's checks made cheaper, plans unchanged (same plan on days 108
  and 156, slots 1000 and 18, default and baseline, clock at half and at once): no copy of what
  a deployment runs per check, the requirements on a package indexed once per plan, a walk tries
  again only the rows a requirement ties to the upgraded package, add_set keeps a queue of rows
  instead of reading the whole list each time. Day 156 slots 1000 in-process: default 0.312 ->
  0.197 s, baseline 0.377 -> 0.205 s, cut short at once 0.326 -> 0.234 s. Own tests 109 pass.
- Slice 2 (this commit): the second cause, and the larger one. A state replaced by reset or
  import stayed alive (the tables the ways keep per state, the days read lately, two functions
  in rule 3's search that name each other) and was freed later by the collector inside some
  timed answer: one pass of 0.41 to 0.47 s, about 230 000 objects. Now Service.replace_state
  drops every name of the old state (planner.forget, state.past) and runs the collector once
  inside the reset or import request; rule 3's search leaves no ring behind. Day 156, slots
  1000, 8 bursts of the Reviewer's kind: slowest answer 0.643 s (before: 0.808 and 0.941 s in
  one burst of five), every plan the full one (862 upgrades). Plans as at 915336e on days 108
  and 156. Own tests 111 pass (tests/test_s3_let_go.py is new and fails without the change).
- Measured after slice 2 (bc604da, 21 Dec 01:24 to 01:46, one run at a time, from source):
  the Reviewer's burst on my saved states of days 108, 144, 156, 168, 170, 173, 175, 177, 178
  and 179 (world_3 standard, largest, seed 1), 6 to 20 bursts a day: slowest answer 0.643 s
  (day 156), every other day under 0.48 s. The Reviewer's rev_time_w3.py (standard 1 12, days
  0 to 168): slowest 0.389 s. The Reviewer's rev_burst_files.py on days 170 to 179: slowest
  0.427 s (was 1.273 s). Details in NOTES-builder.md.
- Checks on bc604da: own tests 111 pass; python tests/stage-3/local.py --src stage-3: 115 OK,
  and 115 OK with PLAN_POLICY=baseline; python tests/stage-2/local.py --src stage-3: 127 run,
  16 failed, 4 skipped, the same 16 as before; tools/loss.py --world 3 standard seed 1 default:
  loss 212667055 as before, slowest answer 0.091 s, broken 0; container built and run with
  --network none: reset, plan, as_of read, export, import, reset answer.
- Closed on my side; reported to the Reviewer and the Lead. The Reviewer rechecks.

## Improvement step (started 21 Dec 02:24 on the Lead's go, box ends 03:54)

- Plan written in NOTES-builder.md ("Stage 3, improvement step on the plan policy — the plan"): the breakdown
  of the baseline's loss first, then six ways (fit, bundle, bridge, whole, wager/guard on world_3, rides for
  sets), measuring and answer-time checks. No code change until the gate passes.
- Breakdown of the baseline's loss measured 21 Dec 01:53-01:57 on 234c93a (scratch script, no change here):
  of the weight a plan leaves open, 65-71 % is outside its windows that day, 24-27 % needs a set and finds every
  slot taken, 3.5-5.8 % needs one upgrade and finds every slot taken, under 3 % nothing can close. The plan
  closes 0.1 % with sets against 1.7-2.3 % with single upgrades. Table in NOTES-builder.md ("where the starting
  policy's loss comes from"). Next: the improvement step when the Lead reports the gate, `bundle` first.
- 02:27 work in progress: ways `fit` and `bundle` in app/policy_bundle.py behind PLAN_POLICY, default still
  `ride`; not measured yet (checker running for wager, guard, bundle). Next: the numbers, then a bound on
  bundle's set search (0.66 s for one plan at the largest size), then `whole`.

- 02:38 work in progress: `bundle` second version (lazy search for sets, at most 3 upgrades); alone 0.278 s on staggered day 169 slots 1000. `wager` 0.9967 and `guard` 1.0029 of the default: dropped. Next: checker on `bundle` and `fit` from a copy, burst on day 169. Default is still `ride`.

- 02:48 work in progress: `bundle` 0.4493 of the starting policy (all checker parts pass), `fit` 0.7885; with PLAN_SET_GUESS=1 bundle 0.4185 (loss part). Shortcut for days whose slots are not scarce. Next: guess 2 and 5, clock share, seeds 4-6, then the default.

- 02:56 candidate: DEFAULT `bundle` (sets weighed first, clock share 0.25, clock counts waiting calls); loss part 0.3872 of the starting policy at clock 0.3; own tests 137 pass. Next: full checker on this commit, bursts on day 169, seeds 4-6 for bundle and fit, documents, container.

- 03:26 notes: table of ways with seeds 4-6 (bundle 0.3094, fit 0.7388 of the starting policy), run-to-run movement, answer times. Spec Tester's check of f1d17c5: one plan over 1 s under 14+18 runs at once. Next: the clock counts the part of a plan it cannot cut, from the service's own records.

- 03:40 e5cd156: clock takes the uncut part of the last plans off the time left; with the clock out after the first finish that plan is the answer. Loss part seeds 1-3, six at once: 0.3877 of the starting policy, 0 broke, slowest 0.376 s (5e7fbe7 before it: 0.3898 but 0.978 s on standard seed 2). Own tests 150 pass. Open: tests and judge parts on e5cd156 (running), bursts on day 169, largest quarter, container.

- 03:44 handed in: e5cd156, default `bundle`. Checker parts tests, judge, loss all PASS on it (0.3877 of the starting policy on seeds 1-3, 0 broke, slowest 0.376 s six at once); seeds 4-6 on f1d17c5 0.3094; day 169 bursts worst 0.365 s of 8; clock 0 gives the starting policy's figure. Open after the step: largest quarter with the tool, bursts on the other profiles' largest quarter, container build, then the stage-ready report.
