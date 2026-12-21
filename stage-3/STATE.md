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

## Answer time of POST /plans under a burst (Reviewer's early notice, c9873f1) — open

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
- Next: the burst itself on days 108, 144, 156, 168, 179 (6 plans, 22 summary, 22 exposures),
  then the reads and the clock if an answer is still over 0.8 s; tests/stage-3; notes; report.
