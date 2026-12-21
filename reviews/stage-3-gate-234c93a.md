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
**The rule:** the stage-3 text, §2 table, says "Concurrent requests | up to 50 in flight" (line 50) and "Per-request timeout | 1 s" (line 52). My seat's rule sends back a build with any answer over four fifths of the limit (0.8 s), and the slowest answer over all runs is the one that counts.

### Setup
- **States** (`rev_save_w3.py`, untimed): world_3 seed 1, largest, for each profile. Service A played the quarter from `stage-3/` source, and A's state was saved just before each of the simulator's `POST /plans`, from day 150 on.
  - Run 1 hit its deadline on day 174 (shared) and day 175 (staggered). Run 2 started from the next day and played the quarter to the end.
  - Final losses: shared 1054523224, staggered 1064601084. The simulator's own slowest answer in run 2 was 0.301 s (shared) and 0.240 s (staggered).
  - The states are in `%TEMP%\rev-c10-w3-states-{shared,staggered}-234c93a`, days 150–179, 30 each.
- **Bursts** (`rev_burst_files.py` with `REV_BURSTS=s1000`), the same burst as f8d3b5a. For each day, service B (own port, fresh data) imported the state and then took 50 requests at once through a barrier:
  - 6 × `POST /plans {"day": d, "slots": 1000}`;
  - 22 × `GET /summary`;
  - 22 × `GET /exposures?limit=500`.
  - Each answer was timed on its own connection.
- **Runs:** pass 1 and one repeat on each profile, which is 120 bursts (2 × 30 days × 2 profiles), each of my runs alone. After the day-169 result I also reran that one day 6 times.
- **Statuses:** every burst gave one `POST /plans 201` and five 409s, and every GET gave 200. No other status appeared.
- **The machine was not quiet:** when I checked after the repeat pass, about 44–49 other Python processes were running. They were started by other seats, not by me.

### Slowest answers, by profile

| Profile | Bursts | Slowest answer | Slowest plan | Bursts over 0.8 s |
|---|---|---|---|---|
| shared | 60 | 0.434 s (day 173) | 0.422 s (day 152) | 0 |
| staggered | 60 | **0.899 s (day 169, repeat)** | **0.833 s (day 169, repeat)** | **1** |

### Slowest per day, over both runs (seconds)

| Day | Shared: slowest plan | Shared: slowest of 50 | Shared: runs | Staggered: slowest plan | Staggered: slowest of 50 | Staggered: runs |
|---|---|---|---|---|---|---|
| 150 | 0.259 | 0.276 | 2 | 0.448 | 0.466 | 2 |
| 151 | 0.390 | 0.390 | 2 | 0.308 | 0.351 | 2 |
| 152 | 0.422 | 0.423 | 2 | 0.256 | 0.336 | 2 |
| 153 | 0.280 | 0.295 | 2 | 0.292 | 0.345 | 2 |
| 154 | 0.369 | 0.369 | 2 | 0.365 | 0.406 | 2 |
| 155 | 0.357 | 0.374 | 2 | 0.274 | 0.299 | 2 |
| 156 | 0.327 | 0.330 | 2 | 0.320 | 0.363 | 2 |
| 157 | 0.237 | 0.313 | 2 | 0.302 | 0.305 | 2 |
| 158 | 0.297 | 0.297 | 2 | 0.297 | 0.318 | 2 |
| 159 | 0.389 | 0.413 | 2 | 0.338 | 0.384 | 2 |
| 160 | 0.309 | 0.342 | 2 | 0.363 | 0.379 | 2 |
| 161 | 0.400 | 0.430 | 2 | 0.425 | 0.425 | 2 |
| 162 | 0.370 | 0.401 | 2 | 0.332 | 0.396 | 2 |
| 163 | 0.277 | 0.280 | 2 | 0.301 | 0.335 | 2 |
| 164 | 0.264 | 0.299 | 2 | 0.369 | 0.371 | 2 |
| 165 | 0.333 | 0.339 | 2 | 0.378 | 0.417 | 2 |
| 166 | 0.340 | 0.340 | 2 | 0.315 | 0.330 | 2 |
| 167 | 0.270 | 0.283 | 2 | 0.368 | 0.409 | 2 |
| 168 | 0.323 | 0.351 | 2 | 0.316 | 0.316 | 2 |
| 169 | 0.373 | 0.394 | 2 | 0.833 | 0.899 | 2 |
| 170 | 0.335 | 0.346 | 2 | 0.496 | 0.589 | 2 |
| 171 | 0.385 | 0.385 | 2 | 0.352 | 0.385 | 2 |
| 172 | 0.297 | 0.386 | 2 | 0.357 | 0.385 | 2 |
| 173 | 0.409 | 0.434 | 2 | 0.348 | 0.407 | 2 |
| 174 | 0.335 | 0.387 | 2 | 0.377 | 0.414 | 2 |
| 175 | 0.353 | 0.353 | 2 | 0.342 | 0.371 | 2 |
| 176 | 0.365 | 0.395 | 2 | 0.360 | 0.410 | 2 |
| 177 | 0.328 | 0.375 | 2 | 0.458 | 0.458 | 2 |
| 178 | 0.291 | 0.313 | 2 | 0.424 | 0.434 | 2 |
| 179 | 0.269 | 0.269 | 2 | 0.391 | 0.391 | 2 |

### Staggered day 169
- **Pass 1:** plan 0.314 s, slowest answer 0.324 s.
- **Repeat:** plan 0.833 s, slowest answer 0.899 s.
  - The single 201 took 0.513 s.
  - The 0.833 s answer is one of the five 409 plans, and the 0.899 s answer is a GET waiting in the same burst.
- **6 more runs of that day alone** (`burst-staggered-day169-x6.txt`), with 44–49 other seats' Python processes running:
  - slowest answers 0.493, 0.433, **0.803**, 0.513, 0.438 and 0.395 s;
  - slowest plans 0.441, 0.419, 0.626, 0.440, 0.417 and 0.349 s.
- **How to repeat it:**
  - Import `%TEMP%\rev-c10-w3-states-staggered-234c93a\day-169.json` (`export`) with `POST /_test/import`.
  - Then send 50 requests at once: 6 × `POST /plans {"day":169,"slots":1000}` as ops, 22 × `GET /summary` and 22 × `GET /exposures?limit=500`.
  - The command is `rev_burst_files.py <stage-3> <port> <states> 169 169 <out>` with `REV_BURSTS=s1000`.
- **Reading:** this is not steady. The same input answers in 0.32–0.51 s in 6 of 8 runs and goes over 0.8 s in 2. The machine was shared with other seats' runs at the time.
  - My rule counts the slowest answer: 0.899 s is over four fifths of the 1 s limit.
  - It is under the 1 s timeout itself, and no answer in the 132 bursts got near 1 s.

## Result
- **Harness:** PASS. Stages 1, 2 and 3 show pass, and the claimed stage is 3.
- **50 in flight, shared largest, days 150–179 at slots 1000:** PASS, slowest answer 0.434 s.
- **50 in flight, staggered largest, days 150–179 at slots 1000:** **over 0.8 s**. The slowest answer was 0.899 s (day 169, the plan 0.833 s), and a rerun reached 0.803 s.
  - Under my rule, this sends the build back for answer time. That is **send-back 2**, the last one; send-back 1 was 550ecfc on 30af77d and 915336e.
  - After this one, no third repair is asked for. Whatever time is still over the line on the commit handed in next gets listed in the verdict as an open fault and does not fail the stage by itself.
- Standard largest was done on bc604da (f8d3b5a, slowest 0.549 s). The code is the same here.
