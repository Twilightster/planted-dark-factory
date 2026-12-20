# STATE — stage 1 (Builder)

- Group in hand: 1 (container, health, storage, reset, errors/check order, auth + /tokens, days, retries).
- Done: all six items of group 1 coded; unit tests tests/test_group1.py 10/10 pass.
- Next: container build + run with network off; then group 2 when the Lead hands it over
  (releases, advisories, scans, deployments, exposures, plans, summary, export/import).
- Last test result: `cd tests && python -m unittest -v test_group1` -> 10 passed.
