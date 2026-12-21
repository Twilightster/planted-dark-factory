# Reviewer: stage 3 verdict on the final commit b6502d8: **PASS**

**Asked:** Lead 3d4148cb.

**The commit:**
- b6502d8 exists.
- `git diff --stat e5cd156 b6502d8 -- stage-3` changes only `stage-3/STATE.md` (+4), so the product is the e5cd156 code that was gated, bug-planted and measured.
- `stage-3/` was last changed in 61e9abc.

**Clone:** `%TEMP%\rev-c10-verdict-s3-b6502d8`, a fresh clone at b6502d8.

**Raw output:** `reviews/stage-3-raw/verdict-b6502d8/`.

## 1. Full harness, default mode, new --out
`-m harness run --track exposure --repo %TEMP%\rev-c10-verdict-s3-b6502d8 --stage 3 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s3-verdict-b6502d8`

The console output is in `harness-console.txt`:
```
  stage 1: pass  (log: ...\rev-s3-verdict-b6502d8\stage-1.log)
  stage 2: pass  (log: ...\rev-s3-verdict-b6502d8\stage-2.log)
  stage 3: pass  (log: ...\rev-s3-verdict-b6502d8\stage-3.log)
  stage 4: fail  (log: ...\rev-s3-verdict-b6502d8\stage-4.log)
highest contiguous stage: 3
claimed stage: 3 on the shipped checks
```
- `report.json` gives revision b6502d81bff835479e1c0f3d3e59871bcd666f8c.
- The stage logs show 8 passed, 12 passed and 6 passed.
- Stage 4 is not built yet and is not part of this stage.

**PASS.**

## 2. tests/stage-3 under both policies
Run as `tests/stage-3/local.py --src stage-3` with `STAGE1_SRC` and `STAGE2_SRC` set to the clone's folders, from source on a free port with fresh data.

| Policy | Result | Raw |
|---|---|---|
| default (`bundle`, PLAN_POLICY unset) | Ran 127 tests in 50.9 s, OK | `team-default*.txt` |
| PLAN_POLICY=baseline | Ran 127 tests in 53.0 s, OK | `team-baseline*.txt` |

**PASS.**

## 3. tests/stage-1 and tests/stage-2 unchanged against stage-3
Run with `python tools/earlier_on_s3.py --tests stage-N --src stage-3`. Each run makes two passes over the same unedited tests: first straight, then through a filter that takes out only the fields the later texts add.

**tests/stage-2** (`s2-on-s3.txt`):
- Result: `straight: ran 127, failed 13; filtered: ran 127, failed 1`, "0 fail for another reason", exit code 0.
- The one left after the filter is `Restart.test_every_stage_2_record_survives_a_hard_kill`, which starts its own service.
- The 13 failing names equal the 13 `S3-42 stage-2 test` lines in DECISIONS: none is missing from DECISIONS and none is extra.

**tests/stage-1** (`s1-on-s3.txt`):
- Result: `straight: ran 177, failed 48; filtered: ran 177, failed 1`, "0 fail for another reason", exit code 0.
- The one left after the filter is `Restart.test_every_record_survives_a_hard_kill`, which starts its own service.
- 22 of the 48 names are `S3-42 stage-1 test` lines. The other 26 each stand in DECISIONS on their `S2 stage-1 test` line, as S3-42 says ("the same 48 tests as against stage-2"). 0 are missing.

**PASS:** they fail only where DECISIONS records it.

## 4. stage-1/ and stage-2/ unchanged since their verdicts
The output is in `trees.txt`.

| Folder | Tree at b6502d8 | Tree at its verdict | Diff | Files | Own .git |
|---|---|---|---|---|---|
| stage-1/ | 39842354e223… | 90a0d3c: 39842354e223… | empty | 37 | none |
| stage-2/ | 34c8ea4a0988… | 1e0bd11: 34c8ea4a0988… | empty | 55 | none |
| stage-3/ | 8d3d742fb446… | — | e5cd156 to b6502d8: STATE.md only | 68 | none |

**PASS.**

## Earlier steps of this stage (same product code)
| Step | Result | Commit |
|---|---|---|
| Gate on 234c93a: harness, container, tests, earlier stages, restart | PASS. Staggered day 169 was 0.899 s, which went to the improvement step | 437a536 |
| Rule audit | PASS | 6fdb3a9 |
| Gate on e5cd156: harness s1–s3 pass, claimed 3; container builds with no network, `/health` 200, also after a kill and start | PASS | 70965f8 |
| 50 in flight, slots 1000, largest quarter of each profile (line 0.8 s) | standard 0.569 s, shared 0.452 s, staggered 0.433 s, day 169 at most 0.428 s: PASS | 70965f8 |
| Planted bugs, 8 (PB7-alt and PB7 planted again on e5cd156; the other six in files unchanged since 234c93a) | team tests 8 of 8, shipped harness 3 of 8 | 6331968, c9011ab, 45015bc |
| Measure, world_3 seeds 7–9 on all three profiles | improved 0.3332 of the starting version (standard 0.4150, shared 0.3078, staggered 0.3011), lower on all 9 quarters, 0 broken, slowest 0.398 s | d5052d3 |

**Planted bugs**, tests that caught each, counted two ways:
- PB1 (S3-02), PB3 (S3-12), PB6 (S3-37) and PB8 (S3-39): caught only by the team's tests.
- PB4 (S3-30) and PB5 (S3-32): caught by both.
- PB7-alt (S3-19), on e5cd156: caught by both.
- PB7 (S3-23), on e5cd156: caught only by the team's tests.
- The test names are in `stage-3-pb-1.md`, `stage-3-pb-2.md` and `stage-3-pb-3.md`.

**Improvement step:** `NOTES-builder.md` (the stage 3 ways table) lists these measured ways with their numbers. That is more than three, so the step was run.
- ride: 0.918;
- guard: dropped, 1.0029 of ride;
- fit: 0.7885;
- bundle v1: dropped, late;
- four bundle variants: 0.4493, 0.4185, 0.4008 and 0.3872;
- the kept bundle with the clock change.

**Copied figures:** `grep -rn -E "world_[123]|import world|starfield|challenges" stage-3/app` finds 0 lines, so the product does not import or name the simulator (`source-checks.txt`). This grep is all I checked for copied figures.

**Answer time:** no open fault. Send-back 2 is fixed on e5cd156.

**Size note:** the largest source file is `policy_common.py` at 295 lines. None is past about 300.

## Verdict
**Stage 3 on b6502d8: PASS.**
- The harness passes stages 1, 2 and 3, and the claimed stage is 3.
- tests/stage-3 passes 127 of 127 under both policies.
- The earlier stages' tests fail only on the S3-42 lines.
- stage-1/ and stage-2/ are unchanged.
- The gate, the planted bugs and the measure are as above, with no open fault.
