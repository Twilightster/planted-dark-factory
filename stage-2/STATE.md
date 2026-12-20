# STATE — stage 2 (Builder)

- Stage 1 is carried forward unchanged in behaviour (see `../stage-1/STATE.md` for its history).
- Group in hand: 1, Ecosystems and Versions — done (commits eb5f667 copy, 435bb82 code and tests,
  then the docs commit; see `git log -- stage-2`).
  - `ecosystem` field with default `plain`, 422 on any other value (release, advisory, scan entry).
  - A package is ecosystem plus name: one internal key `<ecosystem>/<name>`; every record shows
    `ecosystem` beside `package`; a deployment's packages in order of ecosystem, then name.
  - `GET /exposures?ecosystem=`.
  - `app/orders.py`: the grammars and orders of plain, wren, heron, crane; 64-character limit.
  - The same version: `already_released` and `unknown_release` compare versions, not texts;
    records keep the text as written; an upgrade names the release as released.
- Group 2, Plans (slots), Yanks, Freezes, the starting policy — done (commits aa6e037 code, a8183c6 tests
  and docs, then this commit; see `git log -- stage-2`).
  - `app/slots.py`: one slot per `plain` upgrade, one per package and version (the order's sameness) otherwise.
  - `POST /yanks` (feed): 200 with the release as released; 409 unknown_release, already_yanked; a yanked
    release stays released; no plan moves to it.
  - `POST /freezes` (team for its own deployments, ops): 201; 422 on `from` < `day` or `until` < `from`;
    404 for an unknown or another team's deployment; no plan upgrades a deployment on a day it is frozen.
  - `PLAN_POLICY=baseline`: §14 as stage 2 words it (slots as in "Plans", oldest version that still fits,
    passed-over exposures, the walk to the end of the list).
  - The default policy (`ahead`) takes its upgrades in order of worth while they fit the slots; with every
    slot taken a wren, heron or crane pair may ride on a version that already has one.
  - Yanks and freezes are journal ops and part of the state document: kept over a restart and an export.
- Not yet in stage 2: import of a stage-1 export, dashboard (group 3).
- Next: group 3 when the Lead hands it over. The default policy has not been improved for stage 2 yet
  (slots shared across deployments are only used when they fall out of the stage-1 ranking).
- Last test results (20 Dec, about 21:40):
  - `cd stage-2 && python -m unittest discover -s tests` -> 59 passed, 0 failed.
  - Container `c10-builder-s2`, `--network none`: yank, freeze, plan on one slot, kill and start,
    already_yanked, plans of the next two days (frozen, then thawed): all held.
  - `python tools/time_plans_s1.py --src stage-2`, alone, default policy, full volume (plain packages),
    50 in flight: slowest POST /plans 0.471 s, slowest of all requests 0.500 s over 6 rounds.
  - `tools/loss.py --world 2 --seeds 1 --size default` against the service from source on port 18642:
    default policy loss 39,858,334, broken 0, slowest answer 0.035 s; `PLAN_POLICY=baseline` loss
    86,292,676, broken 0, slowest answer 0.033 s.
  - Not run: `tests/stage-2` (Spec Tester) and the harness.
