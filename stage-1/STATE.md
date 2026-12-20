# STATE — stage 1 (Builder)

- Groups done: 1 (container, health, storage, reset, check order, auth + /tokens, days, retries),
  2 (versions, releases, advisories, exploited, scans, deployment record, changes with history) and
  3 (exposures, GET /exposures, GET /summary, POST /plans with the §14 starting policy behind
  `PLAN_POLICY=baseline`, export/import, 50 in flight at full volume).
- Next: whatever the Lead hands over — review fixes, the stage-ready report, then the improvement
  step on the plan policy (three or more ways, a planning clock, answer times).
- Starting policy commit (for comparison later): f325d21 (+ d37ac7a caches, same answers).
- Last commit: see `git log -1 -- stage-1`.
- Last test results (20 Dec, 19:45):
  - `cd stage-1/tests && python -m unittest discover` -> 31 passed, 0 failed.
  - `python tests/stage-1/local.py` (Spec Tester) -> 174 passed, 0 failed.
  - Container, network off, kill and start again: health, K1 replay, stale_time, token_taken all held.
  - Full volume (300 x 30, 3,000 releases, 600 advisories), 50 in flight: slowest 0.56 s; plan with
    1,000 slots 0.15 s; summary 0.04 s (from source on this machine).
  - `tools/loss.py --seeds 1-3` against the image (service with `--network none`, tool in a second
    container on its network): seed 1 71,929,400; seed 2 71,666,129; seed 3 79,355,806;
    TOTAL 222,951,335; broken 0; slowest answer 0.098 s; about 5,205 calls and 47 s per seed.
- Known: through Docker Desktop's published port a request sent as two packets takes 44 ms more
  (see DECISIONS.md); the service itself answers a POST in under 10 ms in the container.
