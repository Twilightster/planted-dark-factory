# STATE — stage 1 (Builder)

- Groups done: 1 (container, health, storage, reset, check order, auth + /tokens, days, retries),
  2 (versions, releases, advisories, exploited, scans, deployment record, changes with history) and
  3 (exposures, GET /exposures, GET /summary, POST /plans with the §14 starting policy behind
  `PLAN_POLICY=baseline`, export/import, 50 in flight at full volume).
- Improvement step done (box 19:47-21:17): five ways measured (NOTES-builder.md, "improvement"
  section). Kept: `ahead` = 7-day span + slot-aware wait, newest version; it runs when `PLAN_POLICY`
  is unset. `PLAN_POLICY=baseline` is the §14 starting version (commits f325d21 + d37ac7a).
- Next: whatever the Lead hands over (review fixes, stage 2).
- Last commit: see `git log -1 -- stage-1`.
- Last test results (20 Dec, 20:50), default policy `ahead`:
  - `cd stage-1/tests && python -m unittest discover` -> 36 passed, 0 failed.
  - `python tests/stage-1/local.py` (Spec Tester) -> 177 passed, 0 failed.
  - Container, network off, kill and start again: health, plan replay, already_planned, stale_time held.
  - `tools/loss.py` against the image (service `--network none`, tool in a second container on its
    network): seeds 1-3 default 103,329,452 (baseline 222,951,335); unseen seeds 4-6 default
    85,289,736 (baseline 195,935,928), largest 297,163,039; largest seed 1 120,617,724 (baseline
    237,703,958); broken 0 in every run.
  - Answer times, image alone: default seeds 1-2 slowest 0.088 s; largest seed 1 0.055 s; default
    seed 1 with `PLAN_CLOCK_SHARE=0` 0.050 s, broken 0.
- Timing repair (20 Dec, 21:00): the planning clock is read for every pair that is scored; the
  weight of an exposure over a span is a closed-form sum; GET /summary keeps its figures until the
  day, an exposure, an exploited mark or a criticality changes. Plans are the same (seed 1 default
  loss 36,548,651 before and after).
  - `python tools/time_plans_s1.py --src stage-1`, alone, default policy, full volume, 50 in flight:
    slowest POST /plans 0.328 s and 0.404 s in two runs, slowest of all 50 requests 0.391 s and
    0.437 s (before the repair 0.916 s and 1.003 s).
  - `cd stage-1/tests && python -m unittest discover` -> 38 passed; `python tests/stage-1/local.py` -> 177 passed.
- Known: through Docker Desktop's published port a request sent as two packets takes 44 ms more
  (see DECISIONS.md); the service itself answers a POST in under 10 ms in the container.
