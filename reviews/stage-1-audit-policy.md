# Stage 1 review step 3b: rule audit of the plan policies, commit 6bbd744

Scope: `git diff c22343c 6bbd744 -- stage-1`. This covers:
- planner.py: +21/-6
- policy_common.py, policy_ahead.py, policy_odds.py, policy_gain.py, policy_spare.py, policy_fade.py
- policy_boot.py and policy_trace.py
- service.py: +3/-1
- tests

**The default at 6bbd744 is `DEFAULT = "odds"`.** The shared working folder has an uncommitted change that sets it to `"ahead"`. That change is the Builder's work in progress and is not audited here.

Runs were made against a fresh clone at 6bbd744, `%TEMP%\rev-c10-s1-pol-6bbd744`. The service was started from source on my own port with a fresh data folder and stopped by its PID. Raw output is in `stage-1-raw/policy/`.

## Result: PASS, no rule broken. One weakness in the planning clock is noted.

| Check | How | Result |
|---|---|---|
| Rule 3: only deployments whose windows include the day | `policy_common.pairs()` keeps a deployment only if `day % 7` is in `values_on(dep, day)` windows, the values in force on that day after changes | PASS |
| Rule 3: only packages the deployment runs | A pair comes only from an open exposure, and an exposure is open only while the package runs (§1 rule 2). The version is read from `deployments[dep]["packages"]` | PASS |
| Rule 3: only to a released version newer than the running one | `options()` reads only `rows[start:]` of `state.sorted_rel`, with `start = bisect_right(keys, key(running))`, so the versions are strictly newer and released. The chosen version is either `first` or `last` of such a row, and `quick()` uses `first` | PASS |
| Rule 3: at most `slots`, at most one per (deployment, package) | `pairs()` builds one Pair per (deployment, package), giving one scored entry per pair, and returns `scored[:slots]` | PASS |
| Rule 4: fewer than slots only when nothing else closes | `choose()` scores every pair where `closable()` holds, meaning some newer release leaves an open advisory. Pairs are never dropped, even after the clock cuts, because cut pairs are scored by `quick()`, which always finds a closing version. A plan therefore runs short only when every closable pair already has its one upgrade | PASS |
| Rules 3 and 4 by test | `drive_s1 --policy odds`, seed 4413: 12 sequences, 1,440 steps, hard restarts mid-sequence, **0 differences** (plans checked against rules 3 and 4). `--policy unset`, which uses the service default, seed 6620: 8 sequences, 960 steps, **0 differences** | PASS |
| Nothing changes what a deployment runs | The policies only read state. The plan op (`state._op_plan`) stores the plan and nothing else. Running versions change only in `_op_scan` | PASS |
| One plan per day | `handlers/plans.py` is unchanged: `already_planned` is checked under the service lock before `make_plan` | PASS |
| PLAN_POLICY=baseline is still §14 word for word | `closing_version`, `in_window`, `candidates` and `baseline` are byte-identical between c22343c and 6bbd744 (a diff of the file up to `POLICIES` differs only on the `POLICIES = {` line). `drive_s1 --policy baseline`, seed 5519: 12 sequences, 1,440 steps, **0 differences** from the model's §14 plan | PASS |
| The plan stays the same across a restart | The plan's upgrades are stored in the journal op (`{"t": "plan", ..., "upgrades": [...]}`) and replayed. A repeated key returns the stored response. The only state outside the store is `policy_common._CACHE`, which is derived from the state object, keyed by its identity and by release and advisory counts, and is rebuilt after a restart, reset or import. `odds.daily_rate` and `ahead.slot_shares` read only stored records (advisories, plans). The driver's hard restarts gave 0 differences | PASS |
| Nothing calls outside the service | No socket, urllib, http or subprocess import in any policy file. The one `open()` is in `policy_trace.py` and appends to a local file only when started through `python -m app.policy_boot` with `PLAN_TRACE` set. `python -m app` never imports it | PASS |
| Planning clock and answer time (§2, 1 s per request) | `service.handle` calls `policy_common.note_call()` before it waits for the lock, so time spent queued counts. `Clock` stops the full scoring at `PLAN_CLOCK_SHARE × PLAN_TIME_LIMIT`, which is 0.5 s by default. See the measurements and the note below | PASS (worst 0.643 s, under 0.8 s, which is four fifths of the limit) |

## Answer time measured

**Withdrawn (db9fb76):** the planning-probe times below may come from a stale c22343c server of mine that was still listening on the same port. See stage-1-loss.md. The full-volume timing in stage-1-recheck-fc05056.md replaces them: worst answer 0.506 s.

- **world_1 at the largest size, seed 63, default policy (odds), with `tools/loss.py`:** slowest answer 0.056 s, 0 broken quarters. Loss was 133,848,470, against 257,453,442 for the starting policy on the same seed (from the audit). This is one seed only; the full measurement of both versions comes after the Builder's hand-in.
- **My own planning probe, `plan_clock_probe.py`:** 300 deployments, each running 16 packages, 586 advisories, 175,800 open exposures and 3 exploited advisories, then POST /plans with 1000 slots, timed by the client. This is inside the §2 volume.

| Setting | Day 7 | Day 14 |
|---|---|---|
| odds, the default | **0.643 s** | 0.528 s |
| odds with the clock turned off (`PLAN_CLOCK_SHARE=100`) | 0.553 s | 0.474 s |
| baseline | 0.464 s | 0.401 s |

On this shape most of the time is spent outside the scoring: building and answering 1000 upgrades, plus the journal write. Even baseline takes 0.46 s. So the clock has little to cut here, and its 0.5 s share does not keep the whole answer under 0.5 s. The worst time of 0.643 s is under the send-back line of 0.8 s, but above the Lead's 0.5 s target.

## Note on the planning clock, not a rule failure

In `policy_common.choose()`, the clock is checked only when `count % 64 == 0`. `count` is the position among *all* pairs, but the check sits *after* `if not pair.closable(): continue`. When the pair at a multiple of 64 cannot be closed, that check is skipped. A fleet where each deployment has 16 pairs and the first one cannot be closed is never checked at all. Building the pairs and options in `pairs()` also happens before the clock is first read.

My probe built exactly this shape (package `aaa`, which no release closes, is first on every deployment). On it, scoring was cheap enough that the time stayed under 1 s. So this weakness made no answer late in any run I made, and I record it as a weakness, not a fault. I sent it to the Builder because it bears on the 0.5 s target the Lead asked for.

## Code notes
- policy_common.py is 222 lines, the largest changed file. No file is near 300 lines.
- An unknown `PLAN_POLICY` value falls back to the default policy. Before this change it fell back to baseline. The spec has no rule on this.
