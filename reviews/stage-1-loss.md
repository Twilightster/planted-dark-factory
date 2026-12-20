# Stage 1 review step 4: measuring both versions at 40eb0ac

`tools/loss.py` was run from a fresh clone at 40eb0ac. The service was started from source on my own port with a fresh data folder. The Builder used seeds 1-6, so I used 71, 83 and 97 at the default size and 109 at the largest. Raw output is in `stage-1-raw/loss-40eb0ac/`.

| Seed, size | Unset (`ahead`): loss | broken | slowest | `baseline`: loss | broken | slowest |
|---|---|---|---|---|---|---|
| 71, default | 33,932,442 | 0 | 0.042 s | 73,930,095 | 0 | 0.047 s |
| 83, default | 35,647,245 | 0 | 0.045 s | 82,287,990 | 0 | 0.061 s |
| 97, default | 33,625,799 | 0 | 0.035 s | 68,081,989 | 0 | 0.031 s |
| default, total | 103,205,486 (-54.0 %) | 0 | 0.045 s | 224,300,074 | 0 | 0.061 s |
| 109, largest | 84,057,043 (-56.9 %) | 0 | 0.043 s | 195,096,603 | 0 | 0.040 s |
| all four quarters | **187,262,529 (-55.3 %)** | **0** | **0.045 s** | 419,396,677 | 0 | 0.061 s |

Result: the build measures better than the starting version on every input. Neither version broke a rule in any quarter. The slowest answer in any of these quarters was 0.061 s, far under 0.8 s, which is four fifths of the 1 s limit.

These numbers come from the same code with PLAN_POLICY unset and with PLAN_POLICY=baseline. The Builder reports the starting version on seeds 1-3 as 222,951,335, against 224,300,074 on my seeds 71/83/97, so the two sets of seeds are about equally hard.

The answers in loss.py's quarters are small. The full-volume time limit is checked separately, by the timing recheck of fc05056.

## A measuring fault of my own, found and corrected in this step

My first unset run reported the starting version's loss: on seed 1 it gave 71,929,400, where the Builder measured 36,548,651. The cause was seven `python -m app` processes of my own, still listening on my port 18471. They were left over from my PB6 race probes (started 20:29 to 20:30) and my clock probe (started 20:41 to 20:42). My `kill` had stopped only the Git Bash wrapper, not the Python child. On Windows a second process can bind the same port, so loss.py's newly started service was not the one that answered. I stopped all seven by PID, checked that no process listens on 18471 or 18472 before each run, and ran again. The table above holds only runs made with the port free. The invalid run is kept as `INVALID-ahead-seed1-stale-server.out`, and the baseline runs on 18472 were unaffected because nothing was listening there.

Earlier results this touches:
- **PB6 race probes (`stage-1-raw/pb/PB6/race-*.txt`):** the bugged runs probably reached a clean c22343c server that was already listening, so they prove nothing. PB6 is still caught by test_4b, because local.py binds a free port.
- **The clock probe in `stage-1-audit-policy.md` (0.643 s, 0.553 s, 0.464 s):** those times may come from a stale c22343c server and are withdrawn. The timing recheck of fc05056 replaces them.
- **Unaffected:** the gate, the audit of c22343c, PB1-8 for the harness, the team tests (local.py binds a free port), the driver (free port), and loss.py on 18472.
