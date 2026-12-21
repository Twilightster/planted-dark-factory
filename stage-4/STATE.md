# STATE — stage 4 (Builder)

- Stage 4 handed over by the Lead on 21 Dec, 04:31 (text in the room, `spec/stage-4.md`; PLAN.md 68c1ac9).
- `stage-4/` is a plain copy of `stage-3/` (7f3f624). The history of stage 3 is in `stage-3/STATE.md`.
- Group 1 (done-when lines 2–3): done, 34c9d3a, accepted by the Lead.
- Group in hand: 2 (lines 4–6): moments, `fix_by` by the severity on the day read, late scans, the past as
  known now. Done: 859b5d2 (slice 1: `app/advisory_log.py`, `app/late.py`, `state.seq`, past reads by the
  severity of the day) and the commit after it (tests `tests/test_s4_group2.py`, 11; notes, five DECISIONS
  lines, README). Examples and open choices: NOTES-builder.md, "Stage 4 — group 2".
- Last test result: `python -m unittest discover -s tests` in `stage-4/`: 179 tests, OK (04:53, 21 Dec).
- Not run yet for stage 4 group 2: the acceptance tests of any stage, the container build, world_4.
- Not covered by a test of mine: a late scan with a freeze or a yank in between; `via` on a past day after a
  late scan.
- Next: group 3 (lines 7–12: `known`, acceptances, upgrades that fail, the stage-3 import with the format
  names of stage 4, the starting policy without accepted exposures) when the Lead hands it over. `known`
  builds on `state.seq` and the numbers kept with scans and advisory entries.

## Group 3 (in hand)

- Slice 1 (65c6ffa): `POST /acceptances`, `accepted_until`, accepted is not overdue and weighs 0, plans leave it off.
- Slice 2: `known` with `as_of` on `GET /exposures` and `GET /summary` (app/moments.py, app/known.py); 198 unit tests OK.
- Slice 3: stage-3 import (own formats are /4, a /3 document is a stage-3 export; state.base: scans before it are stale, `known` starts there); fixture tests/fixtures/stage3-export.json made by the stage-3 service; 206 unit tests OK.
- Acceptance, run once on 74c6330: tests/stage-4 60 run, OK (1 skipped) by default and 60 OK with PLAN_POLICY=baseline; tests/stage-1 49 of 177, stage-2 16 of 127, stage-3 25 of 127 differ, all on fields or rules later stages changed (DECISIONS).
- Slice 4: notes (NOTES-builder.md, group 3), DECISIONS lines, README section.
- Slice 5: the dashboard shows an accepted exposure ("accepted to day N" beside the fix-by day, in place of the days late; the state word stays as the stage-2 text fixes it). Opened in headless Chrome at 390 and 1280 px with long ids: the narrow row was up to 409 px tall (the middle column collapsed to one letter per line); it is now two lines per row (61 px), no sideways scroll; desktop rows 39 px as before. Dashboard unit tests 3 OK.
- Group 3 is reported to the Lead. Not yet run for stage 4: container build with the network off, world_4 (they belong to the stage-ready report).
- Next: what the Lead hands over (review fixes, the improvement step, the stage-ready report).

## Improvement step (Lead's go 74925430, started 05:37, box ends 07:07)

- Slice 1: where the loss of the starting version comes from (NOTES-builder.md, "Stage 4 — improvement") and the
  code of four ways, not measured yet: `app/trust.py` (`doubt`, `hold`, `crew`, `sure`), a factor in
  `policy_ahead.kept_value`, names in `planner.POLICIES`. The default is still `bundle`; baseline untouched.
- Slices 2-3 (96d3908, 1aaebc2): `doubt`, `hold`, `crew`, `late`, `both`, `calm` measured on seed 1; tests `tests/test_s4_trust.py`.
- Slice 4 (110acdd): `spell`, `wait`, `chance`, `even`, `clear`, `quick`, `fresh`; `app/policy_waived.py` (`mend`, `mind`).
- Slice 5 (dadff9b): tests `tests/test_s4_waived.py`; seed 1 on four profiles: quick 0.422, calm 0.430, hold 0.434, bundle 0.469 of baseline.
- Slice 6 (533646d, 522854e): `sharp`; the table of ways in NOTES-builder.md.
- Slice 7 (73c4386, 7fb3f06): the default is `sharp`; on unseen seeds 4-6 (four profiles) sharp 1033404587, quick 1050286772.
- Tests on 73c4386: `python -m unittest discover -s tests` 263 OK; `python tests/stage-4/local.py --src stage-4` 62 run OK (1 skipped) by default, 62 OK with `PLAN_POLICY=baseline`.
- Slice 8: answer times, one run at a time: slowest 0.559 s at the default size (two inputs of every profile), 0.292 s with `PLAN_CLOCK_SHARE=0`, 0.461 s on a largest shared quarter up to day 155 (stopped by my five-minute limit). No rule reported broken.
- The improvement step is reported to the Lead. Not run in this step: the container build with the network off, the acceptance tests of earlier stages.
- Next: what the Lead hands over (review fixes, the stage-ready report).
