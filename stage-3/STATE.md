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
  Next: the Spec Tester's runner (`python tests/stage-3/local.py --src stage-3`), world_3 once per profile,
  reads of the past at full volume with 50 in flight, examples in NOTES-builder.md, DECISIONS, README, container.
- Next: unit tests for group 3 (`tests/test_s3_group3.py`, a stage-2 export as fixture), examples in
  NOTES-builder.md, DECISIONS lines, README; `tests/stage-3` runner; world_3 once per profile.
- Last commit: group 3 slice 1 (see `git log -- stage-3`).
- Last test result: `cd stage-3 && python -m unittest discover -s tests` -> 96 passed, 0 failed (00:45, 21 Dec).
- `python tests/stage-2/local.py --src stage-3` (run once, 00:42): 127 run, 16 failed, 4 skipped; every failure is a
  whole-record comparison that now meets `requires` on a release or `via` on an exposure (stage 3 text:
  "The release record always shows `requires`", "Every exposure gains `via`"). Named to the Lead.
