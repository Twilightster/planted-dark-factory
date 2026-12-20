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
- Group 3, Upgrades and Dashboard — done (commits 4503117 import, ad7e5f9 dashboard, then this commit).
  - `POST /_test/import` takes an `exposure-export/1` document: every package `plain`, the day, plans and kept
    answers stay; a stage-1 answer is repeated as stage 1 gave it. Fixture made by the stage-1 service itself.
  - `GET /dashboard` (`app/dashboard/`): one HTML document, style and script inside; every `data-testid` of the
    text; Open reads `/summary` then `/exposures?limit=50[&ecosystem=]`; a token that is not the ops token shows
    `dashboard-error` and nothing of the fleet; Refresh keeps the token of the last open and the filter.
  - R2-e: a yank or a freeze moves the summary's day (test `tests/test_s2_group3_day.py`); no code change was
    needed, the kept summary is keyed by the day.
- Before the gate, answer time (commits 550f015, 61a49fd, then this commit): the look-ahead policy keeps each
  advisory's weight; connections go to threads that already wait and a thread's turn is 0.5 ms. The cause of
  the late answers and the six timed runs are in `NOTES-builder.md` ("Stage 2 before the gate").
  Results, each run once (20 Dec, 22:07 to 22:20): three runs per policy at full volume with 50 in flight,
  slowest plan 0.39 s (default) and 0.62 s (`baseline`), slowest read 0.40 s and 0.68 s;
  `tools/loss.py --world 2 --seeds 1 --size default` 39,858,334 and 86,292,676, broken 0;
  `python tests/stage-2/local.py --src stage-2` 125 run, 0 failed, 4 skipped; own unit tests 69 of 69.
- Next: the Lead's gate for stage 2, then the improvement step for the default policy (it has not been improved
  for stage 2 yet: shared slots are only used when they fall out of the stage-1 ranking).
- Last test results (20 Dec, about 21:57), each run once:
  - `cd stage-2 && python -m unittest discover -s tests` -> 67 passed, 0 failed.
  - Dashboard in Chromium (Playwright) at 1280 px and 390 px against the service from source: start, three
    refused tokens, open, the four ecosystems, refresh after a change with the token field emptied, the empty
    choice sending no `ecosystem`, a refused token after a good one, no sideways scrolling, no script error,
    no request to another host -> all held at both widths.
  - Container `c10-builder-s2`, built from `stage-2/`, `--network none`: import of the stage-1 export, the eight
    stage-1 answers repeated, `GET /dashboard`, a yank moving the summary day; then kill and start: the answers
    again, a freeze moving the day -> 16 and 15 checks, 0 failed.
  - `POST /plans` at full volume with wren, heron and crane packages sharing slots (54,000 open exposures, 1,000
    slots, about 7,600 upgrades a plan): alone 0.27 to 0.31 s (default), 0.26 to 0.40 s (`baseline`); with 50 in
    flight without a pause 0.41 s in the run with nothing else of mine running, 0.78 s and one 3.66 s in runs
    made while other work ran on the machine. The four runs are in `NOTES-builder.md`.
  - From group 2, not rerun: `tools/loss.py --world 2 --seeds 1 --size default`: default policy 39,858,334,
    `PLAN_POLICY=baseline` 86,292,676, broken 0, slowest answer 0.035 s.
  - Not run: `tests/stage-2` (Spec Tester) and the harness.
- Improvement step after the gate (20 Dec, 22:31 to about 23:25; commits 82a1e93, 126fc3b, 2874148, 0d96aad,
  6471bcc, then this commit) — done.
  - Default policy is now `ride` (`app/policy_group.py` + `app/policy_ride.py`): a slot goes to one `plain`
    upgrade or to one version of a wren, heron or crane package for every pair that gains; in a plan with no
    slot left, deployments with nothing open ride on the versions that have a slot. `PLAN_POLICY=baseline` is
    the starting policy unchanged; `PLAN_POLICY=ahead` is the default of before the step.
  - Ways measured: `group`, `ride`, `wager`, `guard` (two scales), freeze look-ahead (`PLAN_AHEAD_GAP=3`) and
    seven single changes; every number per seed is in `NOTES-builder.md` ("Stage 2, improvement step").
  - World 2, default size, seeds 1-5 total: starting policy 293,795,442; old default 122,317,384; `ride`
    108,470,877. Seeds 6-8 (not used before), default + largest: `ride` 200,422,494, `group` 204,205,119.
  - Last results, each run once (23:05 to 23:17): `python tests/stage-2/local.py --src stage-2` 127 run, 0 failed,
    4 skipped (default) and 127 run, 0 failed (`PLAN_POLICY=baseline`); own unit tests
    `cd stage-2 && python -m unittest discover -s tests` -> 77 passed, 0 failed; tool at default size seeds 1
    and 2 slowest answer 0.04 s, largest size seed 1 0.078 s, `PLAN_CLOCK_SHARE=0` 0.134 s, broken 0 in all;
    full volume with 50 in flight: slowest plan 0.494 s, slowest other request 0.549 s; container
    `c10-builder-s2` built and probed with `--network none`: 16 and 15 checks, 0 failed.
  - Next: the Lead's check of the step. Open choice for the Lead: `PLAN_RIDE` (DECISIONS.md).
