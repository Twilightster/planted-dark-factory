# Stage 1 verdict: repo 90a0d3c (stage-1 = fc05056): PASS

This step ran the full gate once on 90a0d3c, from a fresh clone at `%TEMP%\rev-c10-s1-verdict-90a0d3c`. The clone tracks 37 files under stage-1, stage-1 holds no nested .git, and stage-1 does not differ between fc05056 and 90a0d3c. Raw output is in `stage-1-raw/verdict-90a0d3c/`.

## Gate

**Harness, default mode** (`harness run --track exposure --repo <clone> --stage 1 --out checks-c10\s1-verdict-90a0d3c`), word for word:
```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\s1-verdict-90a0d3c\stage-1.log)
  stage 2: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\s1-verdict-90a0d3c\stage-2.log)
highest contiguous stage: 1
claimed stage: 1 on the shipped checks
```
The stage 1 log ends with `8 passed in 24.98s`. The stage 2 failure is the expected overshoot. There are no earlier stages.

**Container**, built once from stage-1/ (image rev-c10-s1:90a0d3c) and run with `docker run -d --network none -e PORT=8080`:
- **Network:** NetworkMode = none.
- **Health:** `{"status":"ok"}`.
- **Team tests inside the container,** against the service in it: `Ran 177 tests in 57.846s`, `OK`.
- **Kill and restart:** I made 9 keyed writes, one of each kind (2 releases, a refused duplicate release, an advisory, a scan, an exploited mark, a change, a token and a plan), then ran `docker kill` and `docker start`. Afterwards:
  - all 9 repeats gave the first answer back;
  - all 4 reads were the same;
  - the old team token gave 401 and the new one 200;
  - the highest day was kept (a lower day gave 409);
  - `BAD 0`.

Gate: **PASS**.

## Rules (audit list A1-A28 of stage-1-prep.md)

| Rules | Result | Where |
|---|---|---|
| A1-A28, every rule | PASS | Audit of c22343c, 7b84be6 (`stage-1-audit.md`), 192 + 24 checks |
| Plan policies since c22343c: rules 3 and 4, baseline = §14, plan kept across restart, no outside calls | PASS | 3b9a48f (`stage-1-audit-policy.md`) |
| Clock repair and summary cache in fc05056 | PASS | 67bf010 (`stage-1-recheck-fc05056.md`): plans unchanged, 16/16 summary probes, 0 driver differences |
| A2 every record survives kill / restart | PASS | Gate above, on this commit |
| A26 §2 volume, every request < 1 s | PASS | worst 0.506 s at full volume with 50 in flight (67bf010), under 0.8 s |

RULES.md: all 69 stage 1 rows are done (Lead, faabb4c).

## Planted bugs (8 rules, c22343c): `stage-1-pb.md`, e777b70 / af3952b / 664336a

| | Caught |
|---|---|
| Tests that came with the job | **2 of 8** (PB1, PB3) |
| Team tests (tests/stage-1) | **8 of 8**. PB6 is caught by test_08 test_4b (ac66e72) |
| Team driver (drive_s1) | **7 of 8**, all except PB6 |

Every planted bug was caught by a team test that was run.

## Measured, tools/loss.py on 40eb0ac (plans unchanged at fc05056): `stage-1-loss.md`, db9fb76

| Seed, size | Unset (`ahead`) | `baseline` (starting version) |
|---|---|---|
| 71, default | 33,932,442 | 73,930,095 |
| 83, default | 35,647,245 | 82,287,990 |
| 97, default | 33,625,799 | 68,081,989 |
| 109, largest | 84,057,043 | 195,096,603 |
| **Total** | **187,262,529 (-55.3 %)** | 419,396,677 |

The build is better on every input. No quarter broke a rule. The slowest answer in a loss quarter was 0.083 s. The Builder's notes list more than three measured ways, each with its number.

## Open faults

None.

**Verdict: PASS.**
