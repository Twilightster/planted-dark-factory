# Reviewer: stage 3 gate on 234c93a (the final stage-3 commit, code = bc604da)

**What was asked:** Lead e690ee0f. Every other check of the gate already passed on 915336e (`stage-3-gate-915336e.md`, 7946844), and standard largest was timed on bc604da (`stage-3-time-bc604da.md`, f8d3b5a). This gate needs only two things:
1. the harness in default mode with `--stage 3`;
2. 50 in flight on shared largest and staggered largest, the late days at slots 1000, against 0.8 s.

- **Clone:** a fresh clone at 234c93a in `%TEMP%\rev-c10-gate-s3-234c93a`.
  - `git diff --stat bc604da 234c93a -- stage-3` shows only `stage-3/STATE.md` (16 lines), so no code changed since bc604da.
  - `stage-3/` is tracked by the root repo and holds no `.git` of its own.
- **Raw output:** `reviews/stage-3-raw/gate-234c93a/`.

## 1. The job's checking tool (harness), default mode
Command, run from the kickoff folder:

`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-gate-s3-234c93a --stage 3 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-234c93a`

It exited with code 0 after 129 s.

The lines, word for word (from `harness-console.txt`):

```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-234c93a\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-234c93a\stage-2.log)
  stage 3: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-234c93a\stage-3.log)
  stage 4: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-gate-234c93a\stage-4.log)
highest contiguous stage: 3
claimed stage: 3 on the shipped checks
```

**`report.json`:** revision 234c93abdfb5ec5993a48b71003a56c0aa2e6880, mode host, claimed_stage 3, highest_contiguous 3. The stage logs say:

| Stage | Log line |
|---|---|
| 1 | "8 passed in 23.88s" |
| 2 | "12 passed in 48.78s" |
| 3 | "6 passed in 24.61s" |
| 4 | "1 failed in 5.34s" (the probe, which fails as expected since there is no stage 4) |

Each of stages 1, 2 and 3 shows pass on its own line, and the claimed stage is 3. **Harness: PASS.**

## 2. 50 in flight on shared and staggered largest, late days at slots 1000
(In progress.)
