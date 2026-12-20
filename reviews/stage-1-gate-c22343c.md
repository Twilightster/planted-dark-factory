# Stage 1 gate — commit c22343c — PASS

Fresh clone: `%TEMP%\rev-c10-s1-gate-c22343c`, checked out c22343c (contains tests up to a7c3ef1).
stage-1/ tracked by the root repo, no nested .git, no untracked files. Largest source file 183 lines (state.py).

## (a) Harness, default mode, run on the fresh clone
`--out C:\Users\HP\Desktop\df26\c10\checks-c10\s1-01`, report revision c22343cd5b7f, mode host. Lines as printed:
```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\s1-01\stage-1.log)
  stage 2: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\s1-01\stage-2.log)
highest contiguous stage: 1
claimed stage: 1 on the shipped checks
```
Stage-1 log: `8 passed in 28.84s`. Stage 2 is the expected overshoot failure. Raw output: stage-1-raw/gate-c22343c-harness.txt.

## (b) Team acceptance tests, `python tests/stage-1/local.py` (from source)
`Ran 174 tests in 60.926s — OK` (174 pass, 0 fail, 0 skip, test_08_volume included). Raw: stage-1-raw/gate-c22343c-local-source.txt.

## (c) Container
- `docker build` of stage-1/ (image rev-c10-s1:c22343c), built once.
- `docker run -d --network none -e PORT=8080`; NetworkMode = none; /health 200.
- The same 174 tests run **inside the container** against the containerised service (BASE_URL=http://127.0.0.1:8080, SERVICE_SRC=/srv): `Ran 174 tests in 50.450s — OK`. Raw: stage-1-raw/gate-c22343c-container-tests.txt.
- Restart probe (stage-1-raw/restart_probe.py): 9 keyed POSTs, one per kind of record (release ×2, a refused duplicate release 409, advisory, scan, exploited, change, token, plan), plus 4 reads. Then `docker kill` and `docker start`: health 200 at once; all 9 keyed repeats returned the first status and body byte-for-byte (including the 409 refusal); deployment, exposures, summary and advisory reads were identical; the old team token gave 401 and the new one 200; highest day kept (day 6 refused 409 stale_time after the restart). BAD 0.
- No earlier stages to rerun (stage 1).

Verdict for step 1: PASS.
