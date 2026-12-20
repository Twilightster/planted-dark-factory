# Reviewer step 5, stage 2: measure both versions on e0fe2b4 (stage-2/ as handed in at 4ee3e91)

**Commit and clone:**
- Commit e0fe2b4 exists. `git diff 4ee3e91 e0fe2b4 -- stage-2` is empty, and the `stage-2/` tree is 34c8ea4.
- Everything ran on a fresh clone at e0fe2b4, `%TEMP%\rev-c10-measure-s2-e0fe2b4`, from source. Each run had its own port (18471–18480) and a fresh data folder. Each service was stopped by its own PID.
- Raw output is in `reviews/stage-2-raw/measure-e0fe2b4/`:
  - `<policy>-<size>-*.txt/.json` for each loss run, made with `loss_job.sh`;
  - `summary.txt` for the tables below, worked out from those files;
  - `drive-ride-*.txt` for the driver;
  - `time-shared-ride.txt` for the timing run.

## 1. Loss on world_2 (`tools/loss.py --world 2`)
Policies measured:
- `PLAN_POLICY=baseline`: the starting policy of the text.
- `PLAN_POLICY=ahead`: the old default.
- PLAN_POLICY unset: the new default, `ride`, with `PLAN_RIDE=full`.

Seeds: the Lead's seeds 1–5, plus my own 11, 23 and 37. The world has one kind of input; the size is the only thing that varies.

**Default size, 8 seeds**

| Policy | 1 | 2 | 3 | 4 | 5 | 11 | 23 | 37 | Total | Broken |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 86,292,676 | 33,545,621 | 54,541,659 | 59,667,185 | 59,748,301 | 36,314,584 | 60,692,931 | 55,114,132 | **445,917,089** | 0 |
| ahead | 39,858,334 | 16,080,914 | 22,423,741 | 18,487,816 | 25,466,579 | 18,541,266 | 25,642,323 | 21,311,204 | **187,812,177** | 0 |
| **ride** | 35,981,825 | 14,700,815 | 19,344,695 | 16,522,385 | 21,921,157 | 16,325,931 | 20,961,421 | 18,941,331 | **164,699,560** | 0 |

**Largest size** (`--size largest`, the largest quarter within §2's data volume), seeds 1, 2, 11 and 37

| Policy | 1 | 2 | 11 | 37 | Total | Broken |
|---|---|---|---|---|---|---|
| baseline | 192,218,680 | 176,264,877 | 116,902,175 | 178,383,660 | **663,769,392** | 0 |
| ahead | 67,175,757 | 67,970,601 | 55,072,176 | 70,487,886 | **260,706,420** | 0 |
| **ride** | 58,013,434 | 60,504,880 | 47,903,768 | 60,549,413 | **226,971,495** | 0 |

- `ride` is lower than both other policies **on every seed at both sizes**:
  - Default size: 12.3 % under `ahead` and 63.1 % under `baseline`.
  - Largest size: 12.9 % under `ahead` and 65.8 % under `baseline`.
- No quarter broke a rule in any of the 36 quarters. Every run printed `broken 0` and exited 0.
- `ride` seeds 1–5 at default size, and `ride`/`ahead`/`baseline` seed 1 at largest size, equal the Builder's figures in NOTES-builder.md to the unit.
- Largest size ran on 4 of the 8 seeds rather than all 8. Each largest quarter takes about 140 s, so 24 of them did not fit the time box. My own seeds 11 and 37 are among the four.
- Run note: my first `ride` default run (`ride-default.txt`) held seeds 1–5 and 11 in one call. My 290 s limit cut it during seed 11. The ReadError printed there comes from that kill, not from the service. Seed 11 was then run whole in `ride-default-b.txt`.
- The loss runs went up to nine at a time. The slowest answer in any of them was 0.221 s, under `baseline`; for `ride` it was 0.159 s. These are under load, so the answer-time measure is in section 3.

**Kept version:** `ride` is lower than both and breaks 0. **PASS.**

## 2. Spec Tester's driver (`tools/drive_s2.py`, from the clone) under the default policy
Settings: `--policy unset --src1 stage-1`, 20 sequences × 150 steps. Every plan is checked against rules 3 and 4 as stage 2 writes them. The service is killed hard mid-sequence, and every fourth sequence takes over a stage-1 state.

| Seed (mine) | Steps | Differences | Plans with shared slots | Plans on a day with a frozen deployment | Raw |
|---|---|---|---|---|---|
| 70319 | 3,000 | **0**, exit 0 | 12 | 20 | `drive-ride-70319.txt` |
| 15527 | 3,000 | **0**, exit 0 | 16 | 23 | `drive-ride-15527.txt` |

**PASS.**

## 3. 50 in flight at full volume, default policy, run alone
I ran the Builder's `scratch-builder/time_shared.py` with one change: its `SRC` points at the clone's `stage-2`. The copy is `rev_time_shared.py`. No other process of mine was running; I checked ports 18470–18490 and found no loss.py process first.
- **The fleet:** 300 deployments, 100 packages (25 in each ecosystem), 3,000 releases, 600 advisories, and 54,000 open exposures (summary checked).
- **The load:** plans of about 7,700 upgrades.

| Measure | Seconds |
|---|---|
| Slowest plan alone (5 plans; 1000, 40 and 300 slots) | 0.359 |
| Slowest plan with 49 other requests in flight (5 plans) | **0.488** |
| Slowest other request (1,135 requests, none not 200) | **0.535** |

- The limit is 1 s, and four fifths of it is 0.8 s. The largest time measured is 0.535 s, so nothing is late. **PASS.**

## Result: PASS
- **Loss:** `ride` is lower than `ahead` and `baseline` on all 12 seed and size pairs, with 0 broken.
- **Driver:** 6,000 steps under `ride`, 0 differences.
- **Timing:** the slowest answer at full volume with 50 in flight is 0.535 s.
- Nothing goes to the Builder. The verdict follows, with the full gate on the final commit.
