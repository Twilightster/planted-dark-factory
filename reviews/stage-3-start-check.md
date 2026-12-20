# Reviewer: stage 3 start check on d006b6b (the Builder's plain copy) — PASS

Everything ran on a frozen fresh clone at d006b6b5d65a…, `%TEMP%\rev-c10-start-s3-d006b6b`. It does not touch the shared folder, where the Builder is working on group 1. Raw output is in `reviews/stage-3-raw/start-d006b6b/`.

## 1. A plain copy
I compared `git ls-tree -r 4ee3e91 stage-2` with `git ls-tree -r d006b6b stage-3`, path by path, by blob (`copy-check.txt`).

**Files:**
- Both have **55 tracked files** with the same paths.
- **52 are byte-equal.**
- 3 differ, all of them documents that the Builder's commit message names:
  - `README.md`: only the heading, "stage 2" → "stage 3".
  - `RUN.md`: the heading, and the image and container names `exposure-stage-2`/`exposure-2` → `exposure-stage-3`/`exposure-3`. The commands are otherwise the same, including `--network none`.
  - `STATE.md`: rewritten for stage 3. The new text has no history yet; it points back to stage 2.
- Every source file, the Dockerfile and every test fixture are byte-equal. The trees differ only by those three blobs: stage-2@4ee3e91 is 34c8ea4 and stage-3@d006b6b is fbeb655.

**Nothing extra:**
- `find stage-3` for `.git`, `__pycache__`, `*.pyc`, `*.log` and `data`, run right after the checkout, found nothing.
- The `__pycache__` folders that `copy-check.txt` lists afterwards are untracked and were made by my own test runs below.

**Earlier stages and tests:**
- `git diff 4ee3e91 d006b6b -- stage-2` is empty: stage 2 is not edited.
- `git diff 1e0bd11 d006b6b -- tests stage-1 stage-2` is empty: the tests are the ones at the stage-2 verdict.

**PASS.**

## 2. Reference runs against `stage-3/`, unchanged tests
**tests/stage-2** (`local.py --src stage-3`, STAGE1_SRC = the clone's stage-1):

| Policy | Result | Raw |
|---|---|---|
| default (PLAN_POLICY unset) | Ran 127 tests in 73.0 s, **OK** (skipped=4, the baseline-only tests) | `team-s2-default.txt` |
| PLAN_POLICY=baseline | Ran 127 tests in 65.2 s, **OK** | `team-s2-baseline.txt` |

The two runs happened at the same time, not alone. Both passed, so this changes nothing for a reference.

**tests/stage-1 through `tools/s1_on_later.py --src stage-3`:**

| Policy | Result | Raw |
|---|---|---|
| default | `straight: ran 177, failed 48; filtered: ran 177, failed 1`; 1 starts its own service; **0 fail for another reason**; exit 0 | `s1-on-later-default.txt` |
| PLAN_POLICY=baseline | the same: 48 / 1 / 0, exit 0 | `s1-on-later-baseline.txt` |

This is exactly the stage-2 verdict's result, 48/1/0, which DECISIONS records: the added `ecosystem` field, plus the restart test that starts its own service.

**This is the reference for later stage-3 commits:** 127 OK under each policy, and 48/1/0.

## 3. world_3 against the copy
I used `tools/loss.py` at 2cc1956, the world-3 version. The clone at d006b6b holds the older one, which refused `--profile` (exit 2, recorded before this run). Each profile ran with seed 1 at default size, under PLAN_POLICY unset, from the clone's `stage-3`:

| Profile | Result | Raw |
|---|---|---|
| standard | BROKE day 0: `POST /releases {… 'requires': []}` answered 422 "body has an unknown field: requires" | `loss-w3-standard.txt` |
| shared | the same, day 0, first call | `loss-w3-shared.txt` |
| staggered | the same, day 0, first call | `loss-w3-staggered.txt` |

This is the expected starting point. Each service was started by the tool, which stopped it by its own PID.

## Result: PASS
- `stage-3/` is a plain copy of stage-2 at 4ee3e91. Only three documents differ, and only in their names.
- The unchanged stage-1 and stage-2 tests give the stage-2 verdict's results under both policies.
- world_3 stops at `requires`.
- Nothing goes to the Builder.
