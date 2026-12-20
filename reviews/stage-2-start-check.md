# Stage 2 starting check: harness, default mode, HEAD f0c2fe8 (stage-2/ = eb5f667, the plain copy of stage 1)

This is a starting point, not a build target. One run only:
`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-s2-start-f0c2fe8 --stage 2 --out checks-c10\rev-s2-start-f0c2fe8`. The repo was a fresh clone of f0c2fe8.

## Lines quoted from the harness

```
  stage 1: pass  (log: ...\rev-s2-start-f0c2fe8\stage-1.log)
building upgrade source ...\rev-c10-s2-start-f0c2fe8\stage-1 ...
  stage 2: fail  (log: ...\rev-s2-start-f0c2fe8\stage-2.log)
highest contiguous stage: 1
claimed stage: none (a suite passed under 50% of its checks)
```

| Stage | Result | Counts (stage-N.counts.json) |
|---|---|---|
| 1 | pass | 8 of 8 passed |
| 2 | fail | 1 of 12 passed, 11 failed |
| Claimed | none | |

## The stage 2 shipped checks that fail (11)

1. test_a_package_is_its_ecosystem_and_its_name
2. test_versions_compare_in_their_ecosystem[plain-1.9.0-1.10.0]
3. test_versions_compare_in_their_ecosystem[wren-2.0.0-rc.1-2.0.0]
4. test_versions_compare_in_their_ecosystem[heron-9.0-1!0.1]
5. test_versions_compare_in_their_ecosystem[crane-1.0~rc1-1-1.0-1]
6. test_one_version_written_two_ways
7. test_upgrades_to_one_version_share_a_slot
8. test_a_yanked_release_is_never_planned
9. test_a_freeze_answers_what_it_freezes
10. test_the_dashboard_shows_the_summary
11. test_a_small_quarter_in_four_ecosystems_adds_up

The one that passes is test_an_unknown_ecosystem_is_422. The plain copy refuses any `ecosystem` field. I took the 12 names from `pytest --co` (collection only, nothing run) and the failures from the FAILED lines of stage-2.log.

How they fail: 10 fail at their first POST /releases, which answers 422 "body has an unknown field: ecosystem". test_a_freeze_answers_what_it_freezes gets 404 on POST /freezes.

Raw output: `stage-2-raw/start-check-f0c2fe8/` (harness.txt, report.json, both counts files, stage-2-failed-lines.txt).
