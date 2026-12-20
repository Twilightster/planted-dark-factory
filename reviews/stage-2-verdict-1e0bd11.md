# Reviewer verdict: stage 2 on final commit 1e0bd11 — PASS

**Commit and clone**
- Commit 1e0bd11 exists.
- `stage-2/` is tree 34c8ea4, with 55 tracked files and no `.git`, cache or data files. `git diff 4ee3e91 1e0bd11 -- stage-2` is empty.
- `git diff a1b10e0 1e0bd11 -- tests` is empty, so the tests are as at a1b10e0.
- `git diff 90a0d3c 1e0bd11 -- stage-1` is empty: stage-1 has not been edited since its verdict.
- Everything below ran once on a fresh clone at 1e0bd11, `%TEMP%\rev-c10-verdict-s2-1e0bd11`.
- Raw output is in `reviews/stage-2-raw/verdict-1e0bd11/`. Slices were committed as 783a880 and ea0a409.

## 1. The full gate

**Harness, default mode**, run from the kickoff folder:

`.venv\Scripts\python.exe -m harness run --track exposure --repo %TEMP%\rev-c10-verdict-s2-1e0bd11 --stage 2 --out C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-verdict-1e0bd11`

It exited 0 after 111 s. `report.json` gives revision 1e0bd11ab2e6…, mode host. The lines, word for word (`harness-console.txt`):

```
  stage 1: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-verdict-1e0bd11\stage-1.log)
  stage 2: pass  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-verdict-1e0bd11\stage-2.log)
  stage 3: fail  (log: C:\Users\HP\Desktop\df26\c10\checks-c10\rev-s2-verdict-1e0bd11\stage-3.log)
highest contiguous stage: 2
claimed stage: 2 on the shipped checks
```

The logs give these counts per stage:
- Stage 1: 8 passed in 30.06 s.
- Stage 2: 12 passed in 52.88 s.
- Stage 3: 1 failed. That is expected, since no stage 3 exists.

**Every stage up to 2 shows pass.**

**Team suite `tests/stage-2`** (`local.py --src stage-2`, STAGE1_SRC = the clone's stage-1). Each run was alone.

| Policy | Result | Raw |
|---|---|---|
| default (`ride`, PLAN_POLICY unset) | Ran 127 tests in 71.8 s, **OK** (skipped=4, the baseline-only tests) | `team-default.txt` |
| PLAN_POLICY=baseline | Ran 127 tests in 75.2 s, **OK** | `team-baseline.txt` |

**`tools/s1_on_later.py`** runs tests/stage-1 unchanged against stage-2 (`s1-on-later.txt`):
- Result: `straight: ran 177, failed 48; filtered: ran 177, failed 1`, and "0 fail for another reason".
- 47 of the 48 differ only by the added `ecosystem` field.
- The 48th is the stage-1 restart test that starts its own service. Its only difference is `'ecosystem': 'plain'`.
- This is the same as at the gate, and DECISIONS.md records it.

**Container, network off**
- **Build:** `docker build --network none -t rev-c10-s2:1e0bd11 .` from the clone's `stage-2/` built in 9 s, image sha256:94f1a84ee52b… (`container-build.txt`).
- **Start:** `docker run -d --network none` gave `NetworkMode=none`, and `/health` answered 200 from inside.
- **Stage 2 tests 01–04 inside the container:** the clone's tests and stage-1 were copied in, and the tests ran against the container's own service. Result: Ran 120 tests in 21.8 s, **OK** (skipped=4) (`container-stage2-tests.txt`). test_05, the dashboard, needs Chromium, which the image does not hold. It passed in both team runs above.
- **Restart probe** (`restart_probe_s2.py`, `container-restart-probe.txt`):
  - Before the restart: 20 keyed POSTs covering every record kind stage 2 keeps, plus 6 reads.
  - Then `docker kill` and `docker start`.
  - After the restart:
    - Every key repeats its first answer, and the reads are equal.
    - The old token gives 401 and the new token 200.
    - The yank is still already_yanked, and a stale day is refused.
    - The day-5 plan leaves out the frozen d1 and has no upgrade to the yanked release.
  - Result: **BAD 0**.
- The container was removed afterwards.

**Gate: PASS.**

## 2. Stage 2 done-when lines (PLAN.md)

| # | Line | Result | Evidence |
|---|---|---|---|
| 1 | Plain copy carried forward; stage-1 not edited; harness stage 1 and 2 pass, `claimed stage: 2` | PASS | §1; tree and stage-1 diff checks above |
| 2 | Ecosystems | PASS | S2-01..05, test_01; both suites OK |
| 3 | Versions: four grammars and orders; "the same version" | PASS | S2-06..21, test_02; planted bugs S2-08, 14, 18 and 21 caught |
| 4 | Plans: shared slot for wren/heron/crane; plain one each | PASS | S2-22, 23, test_03; planted bug S2-22 caught |
| 5 | Yanks | PASS | S2-24..27, test_03 and 04; planted bug S2-27 caught |
| 6 | Freezes | PASS | S2-28..32, test_03 and 04; planted bug S2-32 caught |
| 7 | Import of a stage-1 export | PASS | S2-33, test_04; planted bug S2-33 caught |
| 8 | Dashboard | PASS | S2-34..42, test_05 (7 OK in each run); audit at 1280 and 390 px, 70/0 (`stage-2-audit.md`) |
| 9 | Starting policy as PLAN_POLICY=baseline | PASS | S2-43, 44; 127 OK under baseline |
| 10 | Stage-1 rules still hold; restart; 50 in flight within 1 s; tests/stage-1 unchanged | PASS | s1_on_later 48/1/0; restart BAD 0; 50 in flight slowest 0.535 s (`stage-2-measure.md`) |
| 11 | Loss measured; the improved one is lower and breaks no rule | PASS | `stage-2-measure.md` (ad708d3): `ride` lowest on all 12 seed and size pairs, 0 of 36 broken |

## 3. RULES rows (RULES.md at 1e0bd11)
- **Agreed examples.** There are 49 stage-2 rows, S2-01..S2-49. The Lead's three comparison sections cover all 49:
  - group 1 is S2-01..21;
  - group 2 is S2-22..32 and 43..46;
  - group 3 is S2-33..42 and 47..49.
  - Each says "Agreed". The one wording point, about a yank or freeze and the summary's `day`, is settled by ruling R2-e.
- **A test for every row.** A test in tests/stage-2 names 48 of the 49 rows (`rules-tests.txt`). S2-49 ("the stage-1 requirements continue to apply") is covered by `tools/s1_on_later.py`, run above.
- **Bookkeeping note for the Lead, not a failure.** In the row table itself, the 41 rows that are not planted-bug rows have empty "Builder example", "ruling", "caught by" and "status" cells (`rules-check.txt`). Their agreement is recorded only in the group sections below the table.

**Planted bugs.** All 8 rows are filled in, and each bug was caught by a test that was run.

| Row | Planted bug | Shipped checks | Team tests (default / baseline) | Commit |
|---|---|---|---|---|
| S2-08 | release lookup matches the version text exactly | caught (2 of 12) | 28 / 28 | e3886f4 |
| S2-14 | wren numeric identifier taken as older than alphanumeric | missed | 28 / 28 | e3886f4 |
| S2-18 | heron `.post` older than no suffix | missed | 6 / 6 | e3886f4 |
| S2-21 | crane `~` placed between end of run and letters | caught (1 of 12) | 13 / 13 | e3886f4 |
| S2-22 | every upgrade takes its own slot | caught (1 of 12) | 4 / 7 | 0a9b875 |
| S2-27 | yanked release stays among the plan's choices | missed | 4 / 10 | 565fe2a |
| S2-32 | last day of a freeze not counted | missed | 11 / 12 | 565fe2a |
| S2-33 | stage-1 import files packages as wren | missed | 2 / 2 | 565fe2a |

- Caught by the tests that came with the job: **3 of 8**.
- Caught by the team's own tests: **8 of 8**, under both policies.

## 4. Measured quality and answer time (from step 5, `stage-2-measure.md`, same stage-2 tree)

Loss totals:

| Size | Seeds | ride | ahead | baseline |
|---|---|---|---|---|
| Default | 8 | 164,699,560 | 187,812,177 | 445,917,089 |
| Largest | 4 | 226,971,495 | 260,706,420 | 663,769,392 |

- 0 of 36 quarters broke a rule.
- The improvement step listed at least three measured ways with their numbers in NOTES-builder.md: `ahead`, `group`, `ride` with rides always, and `ride` with rides in full plans only, plus trial settings.
- The slowest answer at full volume with 50 in flight was 0.535 s. Four fifths of the 1 s limit is 0.8 s. There is no open answer-time fault.

## Verdict: PASS
- Every done-when line and every rule row passes.
- The gate passes on 1e0bd11: harness stage 1 and stage 2 pass with claimed stage 2; 127 OK under each policy; 120 OK inside the network-off container; restart BAD 0.
- All 8 planted bugs were caught by tests that were run.
- Nothing goes to the Builder.
