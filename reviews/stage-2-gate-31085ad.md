# Reviewer gate: stage 2 on commit 6fdcaa3 (stage-2/ as at 31085ad)

**Commit and clone:**
- Commit 6fdcaa3 exists. `stage-2/` tree is 7c1893c with 51 tracked files and no `.git` inside.
- `git diff 31085ad 6fdcaa3 -- stage-1 stage-2 tests` is empty.
- Everything below ran on a fresh clone at 6fdcaa3: `%TEMP%\rev-c10-gate-s2-6fdcaa3`.
- Raw output: `reviews/stage-2-raw/gate-31085ad/`.

## 1. The job's checking tool (harness), default mode
Command, run from the kickoff folder:

`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-gate-s2-6fdcaa3 --stage 2 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad`

- I pointed `--repo` at the fresh clone of 6fdcaa3, not the shared folder. Its `stage-2/` tree is the same, 7c1893c.
- Exit code 0, 98 s.

The lines, word for word (from `harness-console.txt`):

```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-2.log)
  stage 3: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-gate-31085ad\stage-3.log)
highest contiguous stage: 2
claimed stage: 2 on the shipped checks
```

**Results by stage** (from `report.json`, revision 6fdcaa301dae73d9e49bc66413864c4aa06582ac, mode host):
- Stage 1: 8 of 8 passed (`stage-1.log`: "8 passed in 29.11s").
- Stage 2: 12 of 12 passed (`stage-2.log`: "12 passed in 48.78s"). The upgrade source was this clone's stage-1.
- Stage 3: the probe fails, as it should, since there is no stage 3: 0 of 6 passed, stopped after 1 failure.

Stage 1 and stage 2 each read pass, and the claimed stage is 2.

## 2. Team suite tests/stage-2 (local.py --src stage-2), on the clone
| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 125 tests in 65.255s, OK (skipped=4). The 4 skipped are baseline-only tests | team-default.txt |
| PLAN_POLICY=baseline | Ran 125 tests in 77.673s, OK | team-baseline.txt |

## 3. tools/s1_on_later.py (tests/stage-1 unchanged against stage-2)
`straight: ran 177, failed 48; filtered: ran 177, failed 1`. Exit code 0.

- 47 of the 48 fail only because answers now carry the added `ecosystem` field. The filter removes that field, and these pass.
- The remaining 1 is test_07_restart_transfer.test_every_record_survives_a_hard_kill. It starts its own service, so the filter cannot stand in front of it. Its assertion shows the only difference is `'ecosystem': 'plain'` in `packages`.
- 0 fail for another reason.
- Raw: `s1-on-later.txt`.
