# STATE — stage 4 (Builder)

- Stage 4 handed over by the Lead on 21 Dec, 04:31 (text in the room, `spec/stage-4.md`; PLAN.md 68c1ac9).
- `stage-4/` is a plain copy of `stage-3/` (7f3f624: its 68 tracked files, no data, logs or caches).
  The history of stage 3 is in `stage-3/STATE.md`.
- Group in hand: 1 (done-when lines 2–3): amendments, withdrawal, `409 withdrawn`, `amended_day` and
  `withdrawn_day` on every advisory record, `since` on a flag.
- Done: group 1. `app/handlers/amend.py`, `since` and the record in `app/handlers/feed.py`, the ops
  `amendment` and `withdrawal` in `app/state.py`, `exposures.after_amendment`, `parse_in` in `app/service.py`,
  two routes. Examples and open choices: NOTES-builder.md, "Stage 4 — group 1"; seven DECISIONS lines.
- Last test result: `python -m unittest discover -s tests` in `stage-4/`: 168 tests, OK (04:40, 21 Dec),
  18 of them new (`tests/test_s4_group1.py`); two older tests of mine now expect the two new record fields.
- Not run yet for stage 4: the acceptance tests, the container build, world_4.
- Next: group 2 (lines 4–6: moments, `fix_by` by the severity on the day read, late scans, the past as known
  now) when the Lead hands it over. Known to be open until then: an `as_of` before an amendment reads the
  advisory's values of now; `app/state.py` is at 302 lines and the advisory ops move out with group 2.
