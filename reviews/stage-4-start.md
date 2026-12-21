# Stage 4 start check on 7f3f624 (Builder's copy of stage-3 as stage-4/): PASS

**Asked:** Lead 95835dbf. **Clone:** fresh, `%TEMP%\rev-c10-s4-start-7f3f624`, HEAD 7f3f624. Raw output: `reviews/stage-4-raw/start-7f3f624/`.

| # | Check | Result | Raw |
|---|---|---|---|
| 1 | stage-4/ matches stage-3/ file for file | **pass**: git tree of `stage-4` = git tree of `stage-3` = **8d3d742** (also stage-3's tree at b6502d8, so stage-3/ is unchanged since the stage-3 verdict); 68 tracked files each; `git diff --no-index --stat stage-3 stage-4` empty, exit 0; path+mode+blob compare of `ls-tree -r` empty. No differences. | `tree-compare.txt` |
| 2 | No .git, data, logs or caches inside | **pass**: no tracked path matching .git, data, logs, `__pycache__`, `.pyc`, `.log`, `.db`, caches; `git status --ignored stage-4` and a `find` for .git/`__pycache__`/.pyc/.log in the clone show nothing | `tree-compare.txt` |
| 3 | Image builds with `--network none`, /health 200 | **pass**: `docker build --network none` exit 0; `docker run --network none` → NetworkMode=none, `/health` 200 `{"status":"ok"}` (checked from inside the container); again 200 after `docker kill` + `docker start` | `container-build.txt`, `container-run.txt` |
| 4 | tests/stage-3 against stage-4, both policies | **pass**: `tests/stage-3/local.py --src stage-4` with STAGE1_SRC/STAGE2_SRC set to the clone's folders. Default (PLAN_POLICY unset): **Ran 127 tests in 45.0 s, OK**. PLAN_POLICY=baseline: **Ran 127 tests in 41.3 s, OK** | `team-default*.txt`, `team-baseline*.txt` |

Container removed after the check (`docker rm -f`). No process of mine left running.
