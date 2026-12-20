# STATE — stage 3 (Builder)

- Stage 3 handed over by the Lead at 23:51 on 20 Dec (text in the room, `spec/stage-3.md`).
- `stage-3/` is a plain copy of `stage-2/` at 4ee3e91 (tracked files only: no data, logs or caches).
- Group in hand: 1, "Requirements" and "Top-level packages" (`requires` on a release, requires and holds,
  `via` on every exposure).
- Done: the copy (d006b6b); group 1: `app/requires.py`, `requires` on the release op, record and state document,
  `via` on the exposure record (kept per deployment until its next scan).
- Next: group 2 (Plans rules 3 and 4, the starting policy), then group 3 (Reading the past, Upgrades).
- Last commit: group 1 (see `git log -- stage-3`).
- Last test result: `cd stage-3 && python -m unittest discover -s tests` -> 86 passed, 0 failed (23:56); stage 2 at 4ee3e91: `tests/stage-2` 127 run, 0 failed under both
  policies, own unit tests 77 passed.
- `python tests/stage-2/local.py --src stage-3` (run once, 23:57): 127 run, 16 failed, 4 skipped; every failure is a
  whole-record comparison that now meets `requires` on a release or `via` on an exposure (stage 3 text:
  "The release record always shows `requires`", "Every exposure gains `via`"). Named to the Lead.
