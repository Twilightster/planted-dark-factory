# Reviewer: answer time at 50 in flight on bc604da (Builder's timing fix, slice 2): none over 0.8 s

**What was asked:** the Lead's request after send-back 1 for answer time. Run the same 50-in-flight bursts as in 550ecfc (`stage-3-recheck-30af77d.md` §2b) on bc604da, over world_3 seed 1, standard largest (300 deployments, 180 days), days 156–179, with repeats at slots 1000. The slowest answer per day is held against 0.8 s.

## Setup
- **Clone:** a frozen clone at bc604da in `%TEMP%\rev-c10-fix-s3-bc604da`. The service ran from `stage-3/` source on my own ports, 18506–18511, with a fresh data folder each run. I stopped each service by its own handle, and the logs show "stopped service pid".
- **States** (`rev_save_w3.py`): service A played the quarter unchanged. Just before each of the simulator's `POST /plans`, A's state and the simulator's own plan body were saved, outside any timing. These are bc604da's own exports, so the states from 30af77d were not reused.
  - Run 1 saved days 150–174 and hit its deadline on day 175.
  - Run 2 saved days 175–179 and played the quarter to the end. It finished with loss 946213011, so the audit's `as_of` reads now pass; at 30af77d they stopped the run.
  - The simulator's own slowest answer on A, with no burst, was 0.224 s in run 1 and 0.660 s in run 2.
  - The 30 files are in `%TEMP%\rev-c10-w3-states-standard-bc604da`.
- **Bursts** (`rev_burst_files.py`): for each day, service B imported the state and then took 50 requests at once through a barrier:
  - 6 × `POST /plans`;
  - 22 × `GET /summary`;
  - 22 × `GET /exposures?limit=500`.
  - Every burst ran on a fresh import, and each answer was timed on its own connection.
- **Runs:**
  - Pass 1 sent both bursts each day: `{"day": d, "slots": 1000}`, then the simulator's own body (slots 6 or 18).
  - Repeats 1 and 2 sent the slots-1000 burst only (new `REV_BURSTS=s1000` filter in my tool).
  - In all, 96 bursts: each day got 3 bursts at slots 1000 and 1 at the simulator's slots.
  - Nothing else of mine was running during the runs. Other seats share the machine.
- **Statuses:** every burst gave one `POST /plans 201` and five 409s. Every GET gave 200. No other status appeared (summary line 1).

## Slowest answer per day (all three slots-1000 runs, and the simulator-slots run)

| Day | Slowest plan, slots 1000 | Slowest of 50, slots 1000 | Simulator slots | Slowest plan, simulator slots | Slowest of 50, simulator slots | Over 0.8 s |
|---|---|---|---|---|---|---|
| 156 | 0.515 | 0.541 | 18 | 0.204 | 0.210 | no |
| 157 | 0.392 | 0.406 | 18 | 0.232 | 0.233 | no |
| 158 | 0.382 | 0.391 | 18 | 0.203 | 0.216 | no |
| 159 | 0.344 | 0.344 | 6 | 0.216 | 0.234 | no |
| 160 | 0.372 | 0.400 | 6 | 0.188 | 0.220 | no |
| 161 | 0.426 | 0.432 | 18 | 0.216 | 0.219 | no |
| 162 | 0.413 | 0.439 | 18 | 0.182 | 0.229 | no |
| 163 | 0.486 | 0.504 | 18 | 0.189 | 0.217 | no |
| 164 | 0.334 | 0.365 | 18 | 0.324 | 0.324 | no |
| 165 | 0.333 | 0.347 | 18 | 0.182 | 0.208 | no |
| 166 | 0.315 | 0.356 | 6 | 0.162 | 0.201 | no |
| 167 | 0.341 | 0.358 | 6 | 0.181 | 0.192 | no |
| 168 | 0.336 | 0.405 | 18 | 0.220 | 0.242 | no |
| 169 | 0.335 | 0.372 | 18 | 0.240 | 0.240 | no |
| 170 | 0.333 | 0.377 | 18 | 0.260 | 0.266 | no |
| 171 | 0.373 | 0.389 | 18 | 0.265 | 0.265 | no |
| 172 | 0.344 | 0.349 | 18 | 0.207 | 0.248 | no |
| 173 | 0.277 | 0.314 | 6 | 0.232 | 0.257 | no |
| 174 | 0.424 | 0.451 | 6 | 0.367 | 0.367 | no |
| 175 | 0.511 | 0.529 | 18 | 0.279 | 0.312 | no |
| 176 | 0.332 | 0.387 | 18 | 0.230 | 0.230 | no |
| 177 | 0.395 | 0.395 | 18 | 0.274 | 0.306 | no |
| 178 | 0.441 | 0.444 | 18 | 0.236 | 0.271 | no |
| 179 | 0.495 | 0.549 | 18 | 0.342 | 0.343 | no |

Times are in seconds.
- **Slowest answer of all 96 bursts:** 0.549 s, a GET in the day-179 slots-1000 burst.
- **Slowest plan:** 0.515 s, `POST /plans {"day":156,"slots":1000}`, in repeat 2.

## Reading
- On the same days and the same kind of burst:
  - 915336e and 30af77d reached 1.140 s and 1.273 s, with answers over 0.8 s on days 156, 175, 177 and 179.
  - bc604da stays at **0.549 s or less over 4 runs**, which is 69% of the 0.8 s line and 55% of the Lead's 1 s condition.
- **For this measurement, send-back 1 for answer time is cleared on bc604da.**
- **Not covered here:** the full-quarter timing at the default size for every kind of input the tool can make (shared, staggered), and the upper size limit. Those belong to the full gate on the Builder's final fix commit.
- **Raw output** in `reviews/stage-3-raw/time-bc604da/`:
  - `save-standard-1.txt` and `save-standard-2.txt`;
  - `time-late-1.txt`, `time-late-2.txt` and `time-late.jsonl` (pass 1);
  - `time-late-repeat-1.txt`, `time-late-repeat-2.txt` and `time-late-repeat.jsonl`;
  - `time-late-summary.txt`.
