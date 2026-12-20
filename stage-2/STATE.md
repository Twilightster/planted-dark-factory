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
- Not yet in stage 2: slots shared by one package and version, yanks, freezes, the stage-2
  starting policy (group 2); import of a stage-1 export, dashboard (group 3). Plans still count
  one slot per upgrade.
- Next: group 2 when the Lead hands it over.
- Last test results (20 Dec, about 21:30):
  - `cd stage-2/tests && python -m unittest discover` -> 51 passed, 0 failed.
  - Container `c10-builder-s2`, `--network none`: health, releases, advisories, scans, plan, kill and
    start, plan replay, already_planned, stale_time: all held.
  - `python tests/stage-1/local.py --src stage-2` -> 129 passed, 48 failed; every one of the 48 stops
    at the `ecosystem` field stage 2 adds to a record (release, advisory, deployment packages,
    exposure, upgrade), so what those tests check after that line is not checked by this run.
  - `python tools/time_plans_s1.py --src stage-2`, alone, default policy, full volume, 50 in flight:
    slowest POST /plans 0.398 s, slowest of all requests 0.400 s over 6 rounds.
