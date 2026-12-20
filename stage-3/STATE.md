# STATE — stage 3 (Builder)

- Stage 3 handed over by the Lead at 23:51 on 20 Dec (text in the room, `spec/stage-3.md`).
- `stage-3/` is a plain copy of `stage-2/` at 4ee3e91 (tracked files only: no data, logs or caches).
- Group in hand: 2, "Plans" (rule 3's third sentence, the new rule 4) and "A starting policy".
- Done: the copy (d006b6b); group 1 (f3fadbb): `app/requires.py`, `requires` on the release, `via` on the exposure.
  Group 2, slice 1: `app/rule3.py` (may one more upgrade be added; the fewest upgrades of one deployment that
  close an exposure together), `app/policy_start.py` (the starting policy: walks, then sets; `settle` for every
  other way), `state.req_by`, `planner.baseline` and every way in `POLICIES` going through them.
- Next in group 2: examples in NOTES-builder.md, DECISIONS lines, README; `tests/stage-2` once against stage-3;
  answer times of plans on world_3 with 50 in flight. Then group 3 (Reading the past, Upgrades).
- Last commit: group 2 slice 1 (see `git log -- stage-3`).
- Last test result: `cd stage-3 && python -m unittest discover -s tests` -> 96 passed, 0 failed (00:10, 21 Dec).
- `python tests/stage-2/local.py --src stage-3` (run once, 23:57): 127 run, 16 failed, 4 skipped; every failure is a
  whole-record comparison that now meets `requires` on a release or `via` on an exposure (stage 3 text:
  "The release record always shows `requires`", "Every exposure gains `via`"). Named to the Lead.
