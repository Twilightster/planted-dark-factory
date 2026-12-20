# STATE — stage 1 (Builder)

- Groups done: 1 (container, health, storage, reset, check order, auth + /tokens, days, retries) and
  2 (versions, releases, advisories, exploited, scans, deployment record, changes with history).
- Next: group 3 when the Lead hands it over — exposures (open/close/reopen, fix_by, GET /exposures),
  summary, plans (starting policy first), export/import, concurrency check, harness run.
- Open point for group 3: the image was last built and run with network off at group 1; rebuild after group 3.
- Last commit: see `git log -1 -- stage-1`.
- Last test result: `cd tests && python -m unittest discover` -> 25 passed, 0 failed.
