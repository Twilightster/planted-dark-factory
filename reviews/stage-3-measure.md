# Reviewer: stage 3, measure both versions on e5cd156 (world_3, seeds 7, 8 and 9, every profile)

**Asked:** Lead 97f4fe5c, with the start given in 933b9f44.
- Measure the starting version (`PLAN_POLICY=baseline`) and the improved version (the default, `bundle`) with the job's simulator, `challenges\exposure\test\world_3.py`.
- Use seeds 7, 8 and 9 on every profile: standard, shared and staggered. Run at most 6 at a time.

## How it ran
**Clone:** `%TEMP%\rev-c10-measure-s3-e5cd156`, a fresh clone at e5cd156 with 0 dirty files. The service ran from `stage-3/` source.

**Tool:** `tools/loss.py --world 3 --profile <p> --seeds <s> --start "python -m app"`, wrapped in `loss_job.sh` (one quarter per job), at the default size.
- loss.py imports `world_3.py` read-only from the kickoff package.
- For each quarter it starts a service on its own port (18560–18577) with a fresh data folder, then plays every day.
- It then runs the simulator's end-of-quarter audit and stops the service by its PID.
- A quarter on which the service breaks a rule, answers late or misreports is printed as BROKE.

**Machine:** before the start, the process list showed no checker, judge, loss or harness run (0 matches). The 18 quarters ran in three waves of 6, at 04:11, 04:13 and 04:15:
- A: default, standard and shared;
- B: default staggered and baseline standard;
- C: baseline shared and staggered.

**Raw output:** `reviews/stage-3-raw/measure-e5cd156/`.
- `<policy>-<profile>-<seed>.txt/.json`;
- `summary.txt`, which holds the table below, worked out from those files by awk;
- `wave*.start`.

## Loss per quarter

| Profile | Seed | Starting (`baseline`) | Improved (default `bundle`) | Ratio improved / starting |
|---|---|---|---|---|
| standard | 7 | 234,418,135 | 92,364,273 | 0.3940 |
| standard | 8 | 190,695,313 | 102,111,856 | 0.5355 |
| standard | 9 | 220,458,581 | 73,422,349 | 0.3330 |
| **standard** | **7–9** | **645,572,029** | **267,898,478** | **0.4150** |
| shared | 7 | 333,264,823 | 105,115,213 | 0.3154 |
| shared | 8 | 276,140,365 | 110,040,813 | 0.3985 |
| shared | 9 | 322,655,524 | 71,744,523 | 0.2224 |
| **shared** | **7–9** | **932,060,712** | **286,900,549** | **0.3078** |
| staggered | 7 | 335,887,076 | 93,979,386 | 0.2798 |
| staggered | 8 | 254,508,535 | 109,755,161 | 0.4312 |
| staggered | 9 | 316,014,105 | 69,143,164 | 0.2188 |
| **staggered** | **7–9** | **906,409,716** | **272,877,711** | **0.3011** |
| **All 9 quarters** | | **2,484,042,457** | **827,676,738** | **0.3332** |

- The improved version is lower than the starting version **on each of the 9 quarters**. Its worst quarter is standard seed 8, at 0.5355.
- **Over all the inputs measured it is 0.3332 of the starting version**, which is 66.7 % lower.

## Broken rules and late answers
- **Broken:** none. All 18 quarters printed `broken 0 []` and exited 0, with no BROKE line, so the simulator's audit reports no broken rule and no misreport.
- **Late:** none. The slowest answer of every quarter was well under the 1 s limit:
  - improved: at most **0.398 s** (shared seed 7);
  - starting: at most 0.242 s (standard seed 7).
- These are answers within a simulator quarter. The 50-in-flight time on the largest quarter of each profile is in the gate (`stage-3-gate-e5cd156.md`, 70965f8): at most 0.569 s.

## Verdict of this step
The improved version measures better than the starting version on every quarter and in total (0.3332). It breaks no rule and gives no late answer.

By my seat's rules this does not send the build back. Still left for the verdict:
- the Builder's notes on the ways tried, with their numbers;
- the check that no figure was copied from the tool's code.
