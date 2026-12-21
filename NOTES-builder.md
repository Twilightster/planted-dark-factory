# Builder notes

## Stage 1, group 1 — my own examples (from the job text alone; to be copied into RULES.md rows)

- §4 health: `GET /health` -> 200.
- §4 reset: valid body -> 204, then highest day 0; body with extra field `x`, or a team object with `color`, or duplicate token, or `criticality` 6, or `windows` [] / [1,1] / [7], or a deployment naming team `t9` -> 422 validation_failed and old tokens still work.
- §4 order: feed token on `POST /tokens` with a bad body -> 403 (permission before body); ops with bad body -> 422; ops, good body, day below highest and unknown team -> 409 stale_time (stale before state).
- §5: no header / unknown token -> 401 unauthenticated; team token on `POST /tokens` -> 403 forbidden.
- §5 tokens: `{"team_id":"t1","token":"n","day":2}` -> 200 `{"token":{"team_id":"t1","day":2}}`; old `tok-t1` -> 401 afterwards, `n` acts as t1; `{"role":"ops",...}` or both/neither of role and team_id -> 422; team `t9` -> 404; token `tok-t1` (held before) or `tok-ops` (held now) -> 409 token_taken.
- §3 days: accepted day 5, then day 4 -> 409 stale_time; a refused request with day 9 leaves the highest day at 5; day 5 again is accepted.
- §12: same key + same body -> first response again (also after a later, higher day and after a restart; also when the first response was 409 stale_time); same key + other body -> 409 idempotency_key_reuse; no key or 201 characters -> 422.
- §2: `docker kill` then `docker start`: the repeat still returns the first response, the highest day is still 4.

## Stage 1, improvement step on the plan policy (started 19:47, box 90 min, ends 21:17)

Starting version: the §14 policy, commits f325d21 (+ d37ac7a caches, same answers). It is still in
the code as `PLAN_POLICY=baseline` and can be rebuilt from those commits for comparison.
How every number below was measured: `tools/loss.py` in a second container on the service
container's network (DECISIONS.md), service image built from `stage-1/`, `--network none`.
The measuring script is outside the repo (`scratch-builder/run.sh <name> <policy> <seeds> <size> [ENV=..]`).

### Where the starting version loses (one run of every kind the tool makes: default and largest)

Seen by playing the starting version with a diagnostic line per plan (`PLAN_TRACE`, `app/policy_trace.py`),
seed 1 at the default size; the largest size shows the same picture (slots full every day):

| situation after the day's plan | share of the weight left |
|---|---|
| exposure on a deployment outside its window that day | 73.1 % (70.1 % had a fix released) |
| in window, a fix exists, no slot left | 23.7 % |
| no released version closes it | 1.8 % |
| the pair was upgraded, but to a version that leaves this exposure | 0.9 % |
| opened by the plan's own upgrade | 0.4 % |
| of all weight left: past fix_by (x5) 33.8 %, exploited (x10) 16.6 % | |

Slots are the scarce thing: about 29 a day against about 260 pairs (deployment + package) that an
upgrade could close something on; the plan was full on 55 of 57 traced days. So the gain is in
which pairs get the slots and which version they go to, not in spending spare slots.

### The ways, each with the sentence of the text it rests on and its measured loss

Default size, seeds 1-3, total of the three quarters; every run reported `broken 0`.

| way | kind | rests on | seeds 1-3 |
|---|---|---|---|
| baseline (§14) | starting version | §14 | 222,951,335 |
| 1 `gain` | weighs a choice by what it gains against the slot it uses: one upgrade per pair, scored by all the weight it closes minus what it opens, version = the one worth most | §1 rule 3 "at most one per deployment and package", §11 weight | 121,233,228 |
| 2 `ahead`, window gap only (`PLAN_AHEAD_DAYS=0 PLAN_AHEAD_GAP=1`) | looks ahead to the deployment's next window | §1 rule 3 "only deployments whose windows include the plan's day" | 134,527,328 |
| 3 `odds`, window gap only | chances the text gives: expected x10 from `likelihood`, rate from own records | §7 "`likelihood` ... (per mille)", §11 "10 if the advisory's exploited_day <= d" | 136,819,083 |
| 4 `spare`, window gap only | puts unused slots to use: upgrades that open nothing | §1 rule 4 (a plan may only stop short when nothing closable is left) | 134,118,588 |
| 2b `ahead`, fixed span of 14 days | counts the x5 after fix_by on the days it will apply | §11 "5 if d > fix_by" | 114,978,382 |
| 2b with 30 / 60 / 90 days | | | 117,523,370 / 124,172,298 / 126,329,102 |
| 2b with 7 days | | | 112,744,268 |
| 2b 14 days + window gap | | | 112,852,520 |
| 3b `odds`, 14 days | | | 114,133,325 |
| 2c 14 days, newest version of those that leave the same advisories (`PLAN_VERSION=newest`) | counts what is likely to come: later advisories reach old versions | §7 advisories name ranges of versions; §1 rule 3 "a released version newer than the one it runs" | 108,269,244 |
| 2c 7 days | | | 106,453,362 |
| 2c 14 days + window gap | | | 106,411,435 |
| 3c `odds`, 14 days, newest | | | 107,266,702 |
| 2d 7 days + window gap, newest | | | 104,590,735 |
| 2d 4 days + window gap, newest | | | 104,883,182 |
| 3d `odds`, 7 days + window gap, newest | | | 103,946,390 |
| 3d `odds`, 10 / 5 days + window gap, newest | | | 104,522,004 / 103,905,949 |
| 5 `fade`, newest (`PLAN_FADE=any` / `self`) | holds a day ahead for less when the exposure is likely gone by then: closing rate from own records | §8 teams also deploy on their own; §11 "the sum, over its days" | 109,975,773 / 109,842,536 |
| 2e `ahead`, 7 days + slot-aware wait (`PLAN_AHEAD_GAP=2`), newest | counts what a scarce slot is worth later: a window on a day of the week with few slots counts for less, slots per weekday from the service's own plans | §1 rule 3 "at most `slots` upgrades", windows | 103,329,452 (36,548,651 / 32,782,905 / 33,997,896) |
| 3e `odds`, 7 days + slot-aware wait, newest | | | 102,908,084 (36,629,482 / 33,122,439 / 33,156,163) |

Largest size, seed 1: baseline 237,703,958; way 1 `gain` 133,682,216; kept way 2e 120,617,724.

### The two best on inputs not used before (seeds 4-6, both sizes)

| | default s4 / s5 / s6 | largest s4 / s5 / s6 | total |
|---|---|---|---|
| 2e `ahead` | 33,369,170 / 27,326,911 / 24,593,655 = 85,289,736 | 90,584,401 / 93,984,981 / 112,593,657 = 297,163,039 | **382,452,775** |
| 3e `odds` | 33,860,841 / 27,458,584 / 24,353,926 = 85,673,351 | 91,211,825 / 93,866,659 / 114,865,633 = 299,944,117 | 385,617,468 |
| baseline | 65,829,032 / 69,922,675 / 60,184,221 = 195,935,928 | s4 242,927,172 (s5, s6 not run) | |

Kept: 2e `ahead` (7 days + slot-aware wait, newest version). It is what the service runs when
`PLAN_POLICY` is unset; every setting of it is the built-in default (`PLAN_AHEAD_DAYS=7`,
`PLAN_AHEAD_GAP=2`, `PLAN_VERSION=newest`). Against the starting version: seeds 1-3 at the default
size 103,329,452 against 222,951,335 (-53.7 %), unseen seeds 4-6 85,289,736 against 195,935,928
(-56.5 %), largest seed 1 120,617,724 against 237,703,958 (-49.3 %).
The 7-day span is a setting chosen by measurement, not a figure from the tool; the slots per day
of the week and (in `odds`, `fade`) the rates come from the service's own records while it runs.

### Answer times of the kept version (image as built, one run at a time, nothing else of mine running)

| run | loss | slowest answer | broken |
|---|---|---|---|
| default size, seed 1 | 36,548,651 | 0.068 s | 0 |
| default size, seed 2 | 32,782,905 | 0.088 s | 0 |
| largest size, seed 1 | 120,617,724 | 0.055 s | 0 |
| default size, seed 1, `PLAN_CLOCK_SHARE=0` (improving work stopped at once) | 45,370,212 | 0.050 s | 0 |

Slowest answer in any run of the step, also with four runs side by side: 0.232 s. Limit 1 s, a
fifth spare is 0.8 s. The Reviewer's probe at full volume saw 0.643 s for a plan (3b9a48f).

### What the trace shows for the kept way, and what was left untried

With the kept way the weight left still sits outside the window (69-75 %) or behind a full plan
(23-27 %): the slots, not the choice, are the limit now.
Left untried when the box ended (21:17):
- upgrades of pairs with no open exposure when a plan is full (§7: later advisories reach old versions);
- an estimate of the advisories still to come per version, from own records;
- the teams' own deploy rate per deployment (§8), to skip a pair its team is likely to move itself;
- a plan over several days at once with a price per slot for each day of the week;
- taking the newest release even when it leaves one more light advisory.
Holding slots back and filling spare slots had nothing to work with: the plan is full nearly every day.
One unexplained event: `test_policies` once printed "errors=2" right after file edits while
containers were being removed; it passed in every run since (8 runs) and could not be reproduced.

### Timing repair after the step (commit named in STATE.md)

Asked by the Lead after the Reviewer's finding 3b9a48f. `tools/time_plans_s1.py --src stage-1` alone, default
policy, full volume, 50 in flight: slowest POST /plans 0.916 s (slowest of all 1.003 s) before. Where the
time went, each kind of request timed alone: plan 0.13-0.26 s, summary 0.035 s x 14, exposures page and
scan about 0.01 s each. Changes: clock read for every scored pair; span sum closed-form (0.723 s);
summary kept until its figures change (0.328 s and 0.404 s, slowest of all 0.391 s and 0.437 s).
Plans unchanged: seed 1 default loss 36,548,651 before and after.

## Stage 2 group 1 — my own examples, from the stage-2 text alone (20 Dec)

Ecosystems
- No `ecosystem` in a release of `libz` `1.0.0` -> the record says `"ecosystem": "plain"`.
- `"ecosystem": "npm"`, `""`, `null`, `"Heron"` on a release, an advisory or a scan entry -> 422.
- `libz` released as `2.0` in heron and as `2.0` in crane: two packages, both 201; a deployment may run both.
- A scan of wren/abc, crane/zed, plain/mid, heron/abc, crane/abc is shown as crane/abc, crane/zed, heron/abc, plain/mid, wren/abc.
- `GET /exposures?ecosystem=heron` lists only exposures of heron packages; `?ecosystem=npm`, `?ecosystem=` -> 422.
Versions
- plain: `1.9.0` < `1.10.0`; `1.0`, `1.0.0-rc.1` are not plain versions.
- wren: `1.3.9` < `1.4.0-alpha` < `1.4.0-alpha.beta` < `1.4.0-alpha.1` (numeric newer than alphanumeric) < `1.4.0-rc` <
  `1.4.0-rc.2` < `1.4.0-rc.10` < `1.4.0-rc.10.0` (prefix is older) < `1.4.0-7` < `1.4.0` = `1.4.0+exp.7`.
  Not versions: `1.4`, `1.4.0-01`, `1.4.0-a..b`, `1.4.0+`, `1.4.0-1234567890`.
- heron: `1.4.2` < `1.10` < `2.0.dev1` < `2.0a1` < `2.0b1` < `2.0rc1` < `2.0` = `2` = `2.0.0.0.0` = `0!2.0` < `2.0.post3` < `2.0.1` < `1!0.3`.
  Not versions: six release numbers, `2.0c1`, `2.0rc`, `2.0post1`, `2.0rc1.post1`, `01.2`.
- crane: `1.2~~` < `1.2~` < `1.2~rc1` < `1.2` = `1.2-0` = `1.02` = `0:1.2` < `1.2-1` < `1.2a` < `1.2.` = `1.2.0` < `1.2+` < `1.10` < `1:0.1`.
  Not versions: `a1`, `1.2-`, `1.2-3-4`, a run of 10 digits, `1.2_3`.
- 64 characters: wren `1.0.0-` + 58 letters is accepted, with one more letter it is 422 (release, range bound, scan).
- The same version: heron `2.0` released, then `2.0.0` -> 409 already_released; a scan may report it as `0!2.0.0`
  and the deployment and the exposure show `0!2.0.0`; a scan of `2.0.1` -> 409 unknown_release.
- A range `introduced 1.4.0-rc.1, fixed 1.4.0+build.9` of a wren advisory holds `1.4.0-rc.2+exp.7` and not `1.4.0+exp.7`;
  the advisory record shows the bounds as published.
- An upgrade names the release as released: running `1.0.0.0`, fixed `2.0.0`, released `2.0` -> the plan says `2.0`.

## Stage 2 group 2 — my own examples, from the stage-2 text alone (20 Dec)

Plans (slots)
- heron libz to `2.0` on d1, d2, d3: one slot, also when the versions are written `2.0`, `2.0.0`, `0!2` (the order's
  sameness). heron libz to `2.1` on d4: a second slot. crane libz to `2.0`: a third (another package).
- plain liba to `1.1.0` on d1, d2, d3: three slots.
- `slots` 2 with d1 heron libz -> 2.0 and d1 plain liba -> 1.1.0 on the plan: d2 and d3 heron libz -> 2.0 still fit
  (4 upgrades, 2 slots); a fifth to heron libz 2.1 does not.
- Rule 4: `slots` 9 and six closable pairs -> all six are on the plan; `slots` 0 -> an empty plan.
Yanks
- heron libz released as `2.0`; `POST /yanks` with `2.0.0`, day 9 -> 200 and the yank says `"version": "2.0"`.
- The same yank again under another key (`2`, `2.0`) -> 409 already_yanked; under the same key -> the first answer.
- heron libz `2.1` never released -> 409 unknown_release. No `ecosystem` -> plain.
- After the yank: releasing `2.0` again -> 409 already_released (R2-c); a scan reporting `2.0` -> 200.
- Releases 1.0, 2.0, 3.0, advisory fixed 2.0, d1 runs 1.0: before the yank the starting policy says 2.0, after it 3.0.
  With only 2.0 closing and 2.0 yanked: no upgrade for that exposure, under any policy.
Freezes
- ops or the deployment's team: `{"deployment_id": "d1", "from": 12, "until": 15, "day": 10}` -> 201 with the same four fields.
- `from` 9 with `day` 10 -> 422; `until` 11 with `from` 12 -> 422; `from` = `until` = `day` -> 201 (one day).
- Team t2 on t1's d1 -> 404; unknown deployment -> 404, for ops and for a team; feed or scanner -> 403.
- The same body under two keys -> two freezes, both 201 (R2-d).
- Freeze 2..3 on d1: plans of day 1 and 4 may upgrade d1, plans of day 2 and 3 have no upgrade of it, though its
  windows hold every day. A second freeze 5..5: day 5 has none either.
Starting policy
- Ranked list (weight, deployment, advisory): d1 A1 heron libz, d1 A3 plain liba, d2 A1, d3 A1, d4 A2 heron libz
  (needs 2.1), d4 A4 crane libz. slots 2 -> d1 heron 2.0, d1 plain 1.1.0, then d2 and d3 heron 2.0 on the first
  slot; d4's two exposures are passed over and the walk still reaches the end. slots 1 -> d1, d2, d3 heron 2.0 only.
- "The oldest that ... leaves the plan's upgrades taking at most `slots` slots": heron libq 1.0, 1.5, 1.6, 2.0;
  d1 runs 1.6 (advisory fixed 2.0, heavier), d2 runs 1.0 (advisory fixed 1.5). slots 2 -> d2 goes to 1.5;
  slots 1 -> d2 goes to 2.0, the only closing version that still fits.

## Stage 2 group 3 — my own examples, from the stage-2 text alone (20 Dec)

Upgrades (import of a stage-1 export)
- The stage-1 service plays: releases liba 1.0.0 and 1.1.0, advisory A1 fixed 1.1.0, scans of d1 and d2 with liba
  1.0.0, A1 exploited on day 2, a plan of day 2 with 1 slot -> d2 liba 1.1.0. Its export is imported into stage 2
  (204). Then `GET /deployments/d1` shows `{"ecosystem": "plain", "package": "liba", "version": "1.0.0"}`, both
  exposures and the advisory say `plain`, the summary's day is 2.
- "A response completed before the export is repeated exactly as it was": the plan call again under key `p1` ->
  201 with `{"deployment_id": "d2", "package": "liba", "version": "1.1.0"}`, no `ecosystem` in it; the refused
  release under `r3` -> the same 409. Also after a restart.
- "the quarter continues from where the export left it": plain liba 1.1.0 again -> 409 already_released; a release
  with day 1 -> 409 stale_time; a plan of day 2 under a new key -> 409 already_planned; a plan of day 3 -> 201 with
  `"ecosystem": "plain"` in its upgrades; heron liba 1.1 -> 201 (another package). The next export is
  `exposure-export/2` and imports back to the same exposures.
- A foreign document: the stage-1 export with one figure changed (checksum no longer fits), with format
  `exposure-export/3`, a stage-1 state under the name `exposure-export/2`, `{}`, `[]`, `"x"`, the bare state
  -> 422 validation_failed each, and the export afterwards is what it was before.
Dashboard
- `GET /dashboard` with no token, a team token or an unknown token -> 200, an HTML page; `POST /dashboard` -> 405.
- At the start: `dashboard-error` hidden, no `summary-*`, no `exposure-*` to be seen. Refresh or the select before
  any open: still nothing.
- Token `tok-t1` (a team), `nope`, or empty, then Open -> `dashboard-error` visible with a message, nothing of the
  fleet on the page. The same after the fleet was open: the figures and rows go away.
- Token `tok-ops`, Open -> `summary-day` `40`, `summary-open-exposures` `93`, `summary-overdue` `93`,
  `summary-exploited-open` `30`, `summary-risk` `380100` (no grouping, no unit); `exposures` holds 50 rows, the
  first `exposure-dep-000/ADV-crane` with `-package` `crane libz`, `-version` `1.0~rc1-1`, `-due` `31`, `-state`
  `overdue`; `exposure-dep-000/ADV-heron-state` is `exploited` (exploited and overdue: exploited wins).
- Select `crane` -> only the 3 crane rows, in `GET /exposures?limit=50&ecosystem=crane` order; select the empty
  value -> the first 50 of all, and the request carries no `ecosystem` parameter (R2-a).
- A scan closes dep-000's exposures, the token field is emptied, Refresh -> day `41`, filter still `plain`, the
  list starts at `exposure-dep-001/ADV-plain`: the token and the filter were kept.
- Seen in Chromium at 1280 px and at 390 px: no sideways scrolling, a row takes two lines on the phone.
R2-e
- After a scan on day 1 the summary says day 1. A yank with day 3 -> day 3, the other four figures as before. A
  freeze with day fix_by + 1 -> that day, `overdue` 1 and five times the risk: the kept summary follows the day.

### Stage 2 group 3 — POST /plans at full volume with shared slots (measured 20 Dec, about 21:50)

Script outside the repo (`scratch-builder/time_shared.py`): the service from source on port 18642 with a fresh
data folder; 300 deployments, 100 packages (25 of each ecosystem), 3,000 releases, 600 advisories, 30 packages per
deployment, every deployment far behind: 54,000 open exposures on every plan day. A plan of 1,000 slots then holds
about 7,600 upgrades (2,250 each of wren, heron and crane on 75 slots, 925 plain) in a 630 kB answer.
Five plans alone, then five with 49 clients reading without a pause (summary, 500 exposures by ecosystem, 500
exposures after a row, one deployment), so 50 are in flight all the time.

| Run | Policy | Slowest plan alone | Slowest plan, 50 in flight | Slowest read, 50 in flight |
|---|---|---|---|---|
| a | default | 0.308 s | 0.777 s (the others 0.36 to 0.47) | 0.957 s |
| b | `baseline` | 0.403 s | 3.659 s once (the others 0.43 to 0.48) | 3.530 s |
| c | `baseline` | 0.262 s | 0.508 s | 0.963 s |
| d | default | 0.266 s | 0.410 s | 0.445 s |

- Every plan kept its slots (the script counts them) and every read was 200.
- Run d is the only one during which nothing else of mine ran; in b I was writing and running other things on the
  machine, and other seats run services and containers here all the time. The 3.7 s of run b did not come back
  in c or d, and in d the slow reads are the ones that arrive while a plan is being made: they wait for it
  (0.33 to 0.41 s) and then for the reads queued before them.
- Where a plan's time goes (profile of one call on the same state): scoring the 9,000 pairs about a third,
  building the pairs about a third, fitting the slots 15%, the answer and the journal line 10%. Sharing slots is
  not what costs: the starting policy, which has no scoring, takes as long.
- Not done: making the plan itself faster (the weight of an exposure over the days ahead is worked out 54,000
  times a plan and could be kept per advisory and fix-by day). It would take perhaps a fifth off.

### Stage 2 before the gate — where a late answer came from (20 Dec, 22:01 to 22:20)

The Lead's piece: keep each advisory's weight, and find the cause of the 3.66 s plan and the 0.96 s read.

1. Kept weights (550f015). `policy_ahead.kept_value`: the sum for criticality 1 is kept per package, running
   version, open exposures, span and advisories left. On a copy of the full-volume state the plans of 14 days
   at 1,000, 300, 40 and 0 slots are the same lists as before, 56 of 56. In-process a plan takes 0.15 s at
   best where the starting policy takes 0.16 s; the gain is small, since scoring was a third of a plan.
2. The cause (61a49fd). I ran the service under a launcher of my own (`scratch-builder/trace_app.py`, not in
   the product) that times, per request, the wait for the lock, the time under it, the journal line (making
   it, writing it, syncing it), sending the answer, and every collection. One run reproduced it: the first
   plan under load took 1.679 s for its caller and 0.355 s inside the service; the first request of each of
   the 49 new connections took 1.57 to 1.81 s for its caller and none took over 0.49 s inside. So 1.3 s was
   lost before the request was read.
   - Lock: a plan holds it 0.22 to 0.34 s; a read that arrives then waits that long. That is the 0.35 to 0.49 s
     a read still takes during a plan.
   - Collector: the longest collection 0.038 s.
   - Journal: the line of a 1,000-slot plan is 0.9 to 1.15 MB; making it 0.02 to 0.034 s, syncing it 0.005 to
     0.014 s.
   - Accepting: one thread accepts connections. For each it waits for the socket, accepts, starts a thread and
     waits for that thread to run; after each of these it must get its turn to run back, and Python lets the
     running thread keep its turn 5 ms. With 50 busy threads that is some 30 ms a connection, so the last of
     49 connections opened together waits over a second, and a plan sent on a new connection waits behind
     them. Other work on the machine makes each turn longer: the 3.66 s run was made while my tests ran.
   - Fix: 64 threads wait for connections from the start (`WORKERS`), so nothing is started per connection,
     and a thread keeps its turn 0.5 ms (`SWITCH_INTERVAL`).
3. Three runs in a row for each policy, same load as above (five plans alone, then five with 49 clients
   reading without a pause), nothing else of mine running, 22:07 to 22:10:

| Run | Policy | Slowest plan alone | Slowest plan, 50 in flight | Slowest read, 50 in flight |
|---|---|---|---|---|
| 1 | default | 0.234 s | 0.350 s | 0.372 s |
| 2 | default | 0.295 s | 0.388 s | 0.404 s |
| 3 | default | 0.233 s | 0.335 s | 0.366 s |
| 1 | `baseline` | 0.316 s | 0.363 s | 0.389 s |
| 2 | `baseline` | 0.280 s | 0.616 s | 0.676 s |
| 3 | `baseline` | 0.325 s | 0.348 s | 0.383 s |

   The 0.616 s of the second `baseline` run is its first plan under load; the four after it took 0.34 to
   0.38 s. Other seats' work on the machine is the likely reason, not shown.
4. Loss, `tools/loss.py --world 2 --seeds 1 --size default`: default 39,858,334, `PLAN_POLICY=baseline`
   86,292,676, broken 0, slowest answer 0.032 s and 0.025 s. Both as before.
5. Not done: a read still waits while a plan is made (one lock). Making the plan outside the lock would end
   that; it changes the request pipeline and was not asked for.

## Stage 2, improvement step on the plan policy (20 Dec, started 22:31:13, box 90 min, ends 00:01)

Starting version: the starting policy of the stage 2 text ("A starting policy"), in the code since commit
aa6e037 (group 2) and unchanged at the gate commit 6fdcaa3; it is `PLAN_POLICY=baseline` and can be rebuilt
from those commits. The default at the gate was `ahead` (stage 1's kept way with slots counted as stage 2 says).
How every number was measured: `tools/loss.py --world 2` (the job's `world_2.py`) against the service started
from `stage-2/` on a port of its own with a fresh data folder; the script is outside the repo
(`scratch-builder/s2.sh <name> <policy> <seeds> <default|largest> <port> [ENV=..]`). Every run: broken 0.

### Where the loss comes from (one run of every kind the tool makes; shares of the open weight at plan time)

| situation | starting policy, default size, seeds 1 / 2 / 3 | starting policy, largest, seed 1 | `ahead`, seeds 1 / 2 / 3 |
|---|---|---|---|
| deployment outside its windows that day | 68.0 / 68.8 / 69.5 % (a fix was out for 64.9 / 61.9 / 65.8) | 66.4 % | 64.5 / 63.7 / 66.1 % |
| in a window, closable, no slot left | 20.3 / 15.4 / 17.2 % | 24.7 % | 19.7 / 16.6 / 16.4 % |
| no release that closes it yet | 1.9 / 3.7 / 2.0 % | 1.2 % | 3.4 / 6.2 / 4.7 % |
| left open by the version chosen | 0.7 / 0.8 / 1.1 % | | |
| deployment frozen | 0.2 / 0.3 / 0.2 % | 0.1 % | 0.2 to 0.4 % |
| closed by the plan of the day | 8.9 / 11.1 / 9.9 % | 6.5 % | 12.1 / 13.0 / 12.5 % |

Of the open weight 41.4 / 28.6 / 36.6 % was past its fix-by day and 33.0 / 21.1 / 20.3 % exploited. 88 to 90
of 90 plans were full; about 1,000 of 1,300 slots went to `plain` upgrades. So the loss is slots: an exposure
that misses a slot in its window waits for the next window and shows up as "outside its windows". Freezes and
missing fixes are small. A finished quarter of the way `ride` (seed 1; 41,305,642 weight-days) splits into:
`plain` after the first window 55.5 %, `plain` before it 9.2 %, wren/heron/crane after 25.5 %, before 9.7 %.
The ways therefore aim at getting more out of each slot first (shared slots), then at what comes later.

### The ways, each with the sentence it rests on and its measured loss (default size, seeds 1 / 2 / 3 / 4 / 5)

| way | kind | rests on | seed 1 | seed 2 | seed 3 | seed 4 | seed 5 | total | mean |
|---|---|---|---|---|---|---|---|---|---|
| `baseline` | starting version | stage 2 "A starting policy" | 86,292,676 | 33,545,621 | 54,541,659 | 59,667,185 | 59,748,301 | 293,795,442 | 58,759,088 |
| `ahead` | default before the step | stage 1 §11, rule 3 | 39,858,334 | 16,080,914 | 22,423,741 | 18,487,816 | 25,466,579 | 122,317,384 | 24,463,477 |
| 1 `group` | chooses together what only works together: a slot goes to one `plain` upgrade or to one version of a wren, heron or crane package for all the pairs that gain | "the upgrades of one `wren`, `heron` or `crane` package to the same version take one slot together, on however many deployments" | 36,589,064 | 14,832,504 | 19,440,298 | 16,550,556 | 22,045,855 | 109,458,277 | 21,891,655 |
| 2 `ride` = group + free rides | puts to use what the starting version leaves unused: deployments with nothing open move to a version that already has a slot, when that opens nothing | the same sentence, and rule 3 "to a released version newer than the one it runs"; §7 `introduced <= version < fixed` (a newer release is outside an advisory fixed by an older one) | 35,845,357 | 14,681,486 | 19,344,695 | 16,522,385 | 21,877,949 | **108,271,872** | 21,654,374 |
| 3 `wager` = ride + chance of exploit | counts what is likely to come: each exposure weighed with the chance its advisory becomes exploited, from `likelihood` and the service's own count of exploited advisories | §11 "10 if the advisory is exploited" | 35,835,072 | 14,556,346 | 19,325,766 | 16,645,192 | 22,364,198 | 108,726,574 | 21,745,315 |
| 4 `guard` = ride + exposures kept from opening | counts what a scarce thing is worth later: a slot may go to a version for deployments with nothing open yet, worth what the service's own records say it spares | §7 ranges; "take one slot together" | 36,100,240 | 14,745,819 | 19,357,963 | 16,635,552 | 21,974,863 | 108,814,437 | 21,762,887 |
| 4b `guard`, `PLAN_GUARD=0.25` | the same, counted for a quarter | | 35,929,579 | 14,654,945 | not run | 16,522,651 | 21,904,885 | (four seeds 89,012,060; ride on the same four 88,927,177) | |
| 5 `ride`, `PLAN_AHEAD_GAP=3` | looks ahead at freezes: a window on a frozen day is no window | "On a day it is frozen, a plan has no upgrade of it, whatever its windows" | 35,845,357 | 14,689,250 | 19,314,564 | 16,522,385 | 21,911,657 | 108,283,213 | 21,656,643 |

One change at a time from `ride` (seeds 1 / 2 / 3; `ride` itself 69,871,538):

| change | seed 1 | seed 2 | seed 3 | total |
|---|---|---|---|---|
| span of 14 days (`PLAN_AHEAD_DAYS=14`) | 36,177,517 | 15,008,579 | 19,513,957 | 70,700,053 |
| span of 4 days (`PLAN_AHEAD_DAYS=4`) | 36,631,581 | 14,589,738 | 19,250,965 | 70,472,284 |
| wait = days to the next window only (`PLAN_AHEAD_GAP=1`) | 36,806,766 | 14,726,842 | not read | worse on both |
| a shared slot counted 0.7 times (trial setting, not kept in the code) | 36,210,389 | 14,742,644 | 19,606,108 | 70,559,141 |
| a shared slot counted 1.4 times (trial setting, not kept in the code) | 36,515,403 | 14,801,872 | 19,345,087 | 70,662,362 |
| a window with few slots counted for half (trial setting, not kept in the code) | 36,575,970 | 14,900,018 | 19,828,669 | 71,304,657 |
| the same, for a quarter | 37,373,839 | 14,871,612 | 19,807,417 | 72,052,868 |
| rides only in a plan that has no slot left (`PLAN_RIDE=full`, now the default; see below) | 35,981,825 | 14,700,815 | 19,344,695 | 70,027,335 (seeds 4 / 5: 16,522,385 / 21,921,157; seeds 1-5 108,470,877) |

### The two best on inputs not used before (seeds 6 / 7 / 8, both sizes)

| way | default size | total | largest size | total | both |
|---|---|---|---|---|---|
| `baseline` | 34,049,282 / 57,393,453 / 53,939,735 | 145,382,470 | not run | | |
| `ahead` | 16,686,142 / 28,978,307 / 22,635,983 | 68,300,432 | not run | | |
| `group` | 14,513,307 / 25,442,220 / 18,828,583 | 58,784,110 | 39,022,919 / 60,595,855 / 45,802,235 | 145,421,009 | 204,205,119 |
| `ride`, rides in every plan (`PLAN_RIDE=always`) | 13,932,574 / 25,271,894 / 18,701,543 | 57,906,011 | 37,825,480 / 59,687,848 / 44,997,008 | 142,510,336 | 200,416,347 |
| `ride`, rides in full plans only (the default) | 13,932,574 / 25,265,493 / 18,759,808 | 57,957,875 | 37,779,763 / 59,687,848 / 44,997,008 | 142,464,619 | 200,422,494 |

Kept: `ride`. On the unseen seeds it is 1.9 % under `group` and, at default size, 15.1 % under the old default
and 60.1 % under the starting policy; on seeds 1-5 it is 11.3 % under the old default (108,470,877 against
122,317,384) and 63.1 % under the starting policy. Largest size, seed 1: baseline 192,218,680, `ahead`
67,175,757, `group` 59,035,674, `ride` 58,013,434.

Why rides are limited to full plans. With rides in every plan seven of the room's acceptance tests failed
(`tests/stage-2`, `test_02_versions` EndToEnd x6 and SameVersion x1): each has one exposed deployment, slots to
spare, and expects the plan to hold exactly the closing upgrade, while `ride` also moved a deployment with
nothing open. The text allows that upgrade (rule 3; "Which upgrades go on the plan is the service's decision")
and the tool reported broken 0, but the Lead's condition is that every test passes. 88 to 90 of 90 plans are
full in the tool, so limiting rides to full plans costs nothing that can be measured (unseen seeds: 200,422,494
against 200,416,347). `PLAN_RIDE=always` is the other reading.

### Answer times of the kept version (from source, one run at a time, nothing else of mine running, 23:10 to 23:16)

| run | loss | slowest answer | broken |
|---|---|---|---|
| default size, seed 1 | 35,981,825 | 0.04 s | 0 |
| default size, seed 2 | 14,700,815 | 0.04 s | 0 |
| largest size, seed 1 | 58,013,434 | 0.078 s | 0 |
| default size, seed 1, `PLAN_CLOCK_SHARE=0` (improving work stopped at once) | 54,692,941 | 0.134 s | 0 |

Text's full volume with shared slots (`time_shared.py`: 300 deployments, 54,000 open exposures, about 7,700
upgrades a plan): plan alone at most 0.390 s, with 50 requests in flight at most 0.494 s, slowest other request
0.549 s of 1,022, none not 200. Limit 1 s; a fifth spare is 0.8 s. Slowest answer in any loss run of the step,
with up to six runs side by side: 0.252 s.

### Left untried

- Holding a `plain` upgrade back when another exposure of the pair has its fix announced but not released, so
  one slot closes both ("no release that closes it yet" is 3 to 6 % of the open weight).
- The chance that a skipped pair is served at its next window taken from the service's own plans per pair,
  instead of the day's slots as a share of the most seen.
- Yanks ahead: by the text a yank costs nothing ("A scan may still report a yanked release"), so nothing to gain.
- A value for exposures kept from opening on `plain` pairs (it would cost a slot each; the same idea on shared
  slots, way `guard`, measured worse).

## Stage 3 (handed over 20 Dec 23:51) — group 1, "Requirements" and "Top-level packages"

My own examples, from the stage 3 text alone (unit tests: `stage-3/tests/test_s3_group1.py`).

**`requires` on a release**
- wren `app 2.1.0` with `requires: [{libz, 1.2.0 .. 2.0.0}]`, `libz` not released yet -> 201, the record shows the
  same list; a release without the field, or with `[]`, shows `"requires": []`; a plain release may carry it too.
- Ten requirements -> 201; eleven -> 422. Naming `app` itself -> 422. `libz` twice -> 422.
- Not a list (`null`, `{}`, a text), an entry that is not an object, a missing `package` or `range`, a field the
  text does not name (also `ecosystem`), a bad name, `introduced` not older than `fixed`, a version that is not
  one of the release's ecosystem (heron `1.0.post1` on a plain release) -> 422, and nothing is released.
- Heron order: `1.0 .. 1.0.post1` is a range (a post-release is newer), `1.0.post1 .. 1.0` is 422.
- The same release again, with the same `requires`, is 409 `already_released`, also after a restart.

**requires and holds**
- `app 2.1.0` lists `libz 1.2.0 .. 2.0.0`; `app 2.2.0` lists nothing. A deployment that runs `app 2.1.0`: app
  requires libz. With `libz 1.4.0` the requirement holds; with `libz 2.0.0` it does not (`fixed` is outside);
  without `libz` it does not; a plain `libz` is another package and does not count.

**top-level and `via`**
- d1 runs `libz 1.4.0`, `worker 1.0.0`, `api 1.0.0`; both clients list `libz`; A1 on `libz`, A2 on `api`:
  A1 `via: ["api", "worker"]` (package order: names as strings), A2 `via: ["api"]` (top-level itself).
- d1 runs only `libz`: `via: ["libz"]`.
- Add `top 1.0.0`, which lists `api`: A1 `via: ["top", "worker"]`, A2 `via: ["top"]`; `api` is not top-level now.
- A package requires another whether or not the requirement holds: `api` lists `libz >= 9.0.0`, d1 runs
  `libz 1.4.0` -> `libz` is not top-level, `via: ["api"]`.
- `a` lists `b` and `b` lists `a`, both run: neither is top-level, an exposure on `a` has `via: []`.
- A listed package the deployment does not run changes nothing. heron `libz` beside wren `libz` and wren `api`
  (lists `libz`): the heron exposure has `via: ["libz"]`.

## Stage 3 — group 2, "Plans" and "A starting policy" (handed over 20 Dec 23:58)

My own examples, from the stage 3 text alone (unit tests: `stage-3/tests/test_s3_group2.py`). Code:
`stage-3/app/rule3.py` (the requirement check and the set search), `stage-3/app/policy_start.py` (the starting
policy and `settle`, which every other way goes through).

**Rule 3, third sentence** ("every requirement of an upgraded package holds, and so does every requirement on an
upgraded package")
- d1 runs `libz 1.0.0` and `app 1.0.0`; `app 1.0.0` lists `libz 1.2.0 .. 2.0.0` (it does not hold now, and nothing
  forbids that). A1 covers `libz` below 1.1.0; libz has 1.1.0, 1.2.0, 1.3.0, 2.0.0. `libz -> 1.1.0` closes A1 but
  the requirement on the upgraded libz would not hold; `1.2.0` and `1.3.0` are allowed, `2.0.0` is not.
- `tool 2.0.0` lists `libq`, d1 runs only `tool 1.0.0`, A1 covers tool below 2.0.0: `tool -> 2.0.0` is not allowed
  (a requirement on a package that is not run does not hold; Lead's reading 1). With `tool 3.0.0` released and
  listing nothing, `tool -> 3.0.0` is.
- `a 1.0.0` lists `b` from 5.0.0 on and d1 runs `b 1.0.0`; neither is upgraded. `c 1.0.0 -> 2.0.0` on d1 is
  allowed: only requirements of and on upgraded packages are named.
- "A deployment's upgrades on one day are carried out at the same time": the check looks at what the deployment
  runs after all its upgrades of the plan, never at a step between them.

**Rule 4 as replaced** (the text's example)
- d1 runs `libz`, `api`, `worker` at 1.0.0; both clients list `libz` below 1.1.0; A1 covers libz below 1.1.0;
  `api 2.0.0` lists libz from 1.1.0, `worker 2.0.0` lists libz 1.1.0 .. 2.0.0; libz has 1.1.0 and 2.0.0.
  With 3 slots (or 9): the plan holds `libz -> 1.1.0`, `api -> 2.0.0`, `worker -> 2.0.0`; an empty plan is
  not allowed. `libz -> 2.0.0` is in no plan (the worker's requirement). With 2 slots: `[]`.
- d2 runs the same three and d3 only `libz 1.0.0`: with 3 slots the starting policy moves all seven (three slots,
  each shared); with 1 slot only `d3 libz -> 1.1.0`.
- Rule 4 speaks of sets "added to the plan": a way that has moved d3 to `libz 2.0.0` and has two slots left keeps
  rule 4 with d1 and d2 left open, since no set of theirs fits the two slots beside it. Legal, and a loss the
  improvement step can look at.

**The starting policy**
- The oldest version that closes and that rule 3 allows: the first example gives `libz -> 1.2.0`.
- Walk again: d1 runs `libz 1.0.0`, `app 1.0.0`; `app 2.0.0` lists libz from 2.0.0; A1 on app (heaviest), A2 on
  libz, A3 on d2's plain `liba` (lightest). 3 slots: walk 1 passes A1 over, adds `libz -> 2.0.0` and
  `liba -> 1.1.0`; walk 2 adds `app -> 2.0.0`. 2 slots: walk 1 takes both slots, A1 stays open (a walk goes to
  the end of the list before the next one starts). 1 slot: `libz -> 2.0.0` only.
- A set with the fewest upgrades: `app 1.0.0` lists libz below 2.0.0, `app 2.0.0` lists libz from 2.0.0,
  `app 3.0.0` lists libz from 2.0.0 and `core` from 2.0.0; A1 covers libz below 2.0.0. The set is
  `{libz -> 2.0.0, app -> 2.0.0}` (two), not the three with `app 3.0.0` and `core`. With 1 slot: `[]`.

**How the set search works** (`rule3.Board.closing_set`): start from each version of the exposure's package
outside the advisory's ranges, oldest first; while a requirement of or on a moved package is broken, mend it by
moving the required package into the range or the requiring one to a newer release (each package once, none the
plan already moves, never past the slots, shared slots counted as stage 2 counts them); keep the smallest set
found, the first of equals. Every set that works contains such a chain of mends, so "none" is exact.

**The other ways** (`policy_start.settle`): the upgrades a stage-2 way proposes are added in its order when rule 3
allows each; one that is refused waits for the others and is tried again. If any stays refused, the plan is
finished the starting policy's way (walks, then sets), so it ends with a slot free only when rule 4 lets it.
With no requirement on record the stage-2 answer is returned as it is.

### Stage 3 group 2 — plan answer times at full volume (measured 21 Dec, 00:22 to 00:38 machine clock)

How: one largest world_3 quarter per profile played with the Reviewer's `tools/loss.py` from source (default
policy, 300 deployments, 180 days), then the service started again on a copy of that quarter's data folder and
asked for ten plans on the days after: five alone, five while 49 other calls (lists, summaries, pages) were in
flight. Slots asked: the most the world asked (18), twice that (36), and `slots: 1000`, the upper end the text
allows, which leaves most slots free and so makes the walks and the set search work longest. One run at a time,
nothing else of mine running.

| profile (seed) | open exposures | slowest answer in the played quarter | slowest plan alone | slowest plan with 50 in flight |
|---|---|---|---|---|
| standard (1) | 10,149 | 0.502 s | 0.435 s (1000 slots, 850 upgrades) | 0.501 s (1000 slots, 946 upgrades) |
| shared (4) | 5,916 | 0.269 s | 0.269 s (1000 slots, 991 upgrades) | 0.335 s (1000 slots, 991 upgrades) |
| staggered (1) | 9,088 | 0.305 s | 0.163 s (1000 slots, 824 upgrades) | 0.343 s (1000 slots, 850 upgrades) |

With the world's own slot counts (18, 36) a plan took 0.02 to 0.20 s alone and 0.13 to 0.32 s with 50 in flight.
Every figure is under 1 s with more than a fifth to spare. No plan in the three quarters broke a plan rule (each
quarter still ends at the world's first `as_of` read, which is group 3).

Before 30af77d this did not hold: on the shared quarter a `slots: 1000` plan took 2.95 s alone and 2.44 s with 50
in flight. The time went into the set search (121,718 search nodes in 485 searches) and into 186 full walks.
What 30af77d changed, with every plan unchanged (36 plans — four ways, nine slot counts — compared equal with
6ccc318 on the played shared quarter):
- the search remembers the move-sets it has looked at, so one reached by two orders of mends is searched once;
- what a deployment runs is kept as version keys, so no version text is parsed inside the search;
- a mend that cannot work is not tried: a requirement whose two packages can both no longer move ends the branch,
  and a requiring package moves only to a release whose requirement the staying package meets;
- a start version from which no set was found stays known while the deployment's upgrades are unchanged (and, if
  the slots cut that search, while the plan is unchanged);
- a walk visits only the rows that fell due: those of a deployment whose upgrades changed and those of a package
  that took a new shared slot. It is still one pass in list order; a row that falls due behind the place the
  pass has reached waits for the next walk.

`python tests/stage-2/local.py --src stage-3` (once, about 00:39): 127 run, 16 failed, 4 skipped. All 16 are whole-record
comparisons that now meet `requires` on a release or `via` on an exposure (checked in the full output: every
failure block names one of the two); the same 16 as at 23:57.

## Stage 3 — group 3, "Reading the past" and "Upgrades" (handed over with group 2, begun 21 Dec 00:41)

My own examples, from the stage 3 text alone (unit tests: `stage-3/tests/test_s3_group3.py`, the story below is
its `story`). Code: `stage-3/app/past.py` (a `Day` read from the records the state keeps anyway),
`stage-3/app/upgrade.py` (older state documents), `scans` per deployment, `state.floor`.

The story, fleet d1 (criticality 5), d3 (3), d4 (2), every day a window; wren `libz 1.0.0`, `1.1.0`;
`api 1.0.0` and `worker 1.0.0` each list libz; A1 covers libz below 1.1.0, severity 50.
day 1 d1 scans libz 1.0.0 + api · day 2 d4 scans libz 1.0.0 · day 3 d1's criticality becomes 1, A1 is flagged
exploited · day 4 d1 scans libz + api + worker · day 5 d4 scans libz 1.1.0 · day 6 d3 scans libz 1.0.0 and, the
same day, libz 1.1.0 · day 7 a release.

**"a day, an integer from 0 to the highest accepted `day`. Anything else is `422 validation_failed`, checked
after `limit` and `after`"**
- `as_of=0` .. `as_of=7` answer 200; `as_of=8`, `-1`, `x`, `1.0`, empty, `1e0`, ` 1`, and `as_of` given twice
  are 422. `limit=0&as_of=99` names `limit`, `after=x&as_of=99` names `after`; `as_of=99&ecosystem=nope` and
  `as_of=99&deployment_id=nope` name `as_of` (422 before 404, the Lead's ruling); `as_of=1&deployment_id=nope`
  is 404 as without `as_of`.
- `as_of=7`, the highest accepted day, is the present: the answer is the one without `as_of`.

**"the fleet as it stood at the end of that day, after every request whose `day` was at most `as_of`, and
nothing later" / "those open at the end of that day, with the `version` and `via` they had then"**
- `as_of=0`: none. `as_of=1`: d1/A1, version 1.0.0, via `["api"]`. `as_of=2`: d1/A1 and d4/A1 (via `["libz"]`).
- `as_of=4`: d1/A1 has via `["api", "worker"]`, the scan of day 4; at `as_of=3` it is still `["api"]`.
- `as_of=5` and `6`: d1/A1 alone. d4 closed on day 5. d3's exposure opened and closed on day 6: it was open
  at the end of no day, so no `as_of` shows it.

**"`exploited` is whether the advisory's `exploited_day` is at most `as_of`, and `overdue` whether `as_of` is
greater than `fix_by`"**
- `as_of=2`: exploited false on both; `as_of=3`: true on both (flagged on day 3).
- d1/A1 has `fix_by` F. With a later request on day F+2: `as_of=F` overdue false, `as_of=F+1` overdue true.

**"The summary's `day` is `as_of`, and its counts and `risk` are worked out from those exposures with weights
on that day (§11)"**
- `as_of=1`: 1 open, risk 5·50 = 250. `as_of=2`: 2 open, 5·50 + 2·50 = 350. `as_of=3`: d1's criticality is 1
  from that day and A1 is exploited: (1·50 + 2·50)·10 = 1500, exploited_open 2. `as_of=5`: 1 open, 500.
- `as_of=F+1`: 1 open, overdue 1, risk 1·50·10·5 = 2500.

**"Every other query parameter of `GET /exposures` applies as without `as_of`"**
- `as_of=2&deployment_id=d4`: d4 alone. Team t2's token with `as_of=2`: d4 alone; with `deployment_id=d1`: 404.
  `as_of=2&ecosystem=heron`: none. `as_of=2&limit=1`: d1, `has_more` true; `&after=d1/A1`: d4, `has_more` false.

**"the criticality and windows it had then, what its latest scan up to that day reported, and that scan's `day`
as `last_scan_day` (`null` when there was none)"**
- d1 `as_of=0`: criticality 5, no packages, `last_scan_day` null. `as_of=2`: 5, api + libz, 1. `as_of=3`: 1, the
  same packages, 1. `as_of=4`: 1, api + libz + worker, 4. d4 `as_of=4`: libz 1.0.0, 2; `as_of=5`: libz 1.1.0, 5.
  d3 `as_of=6`: libz 1.1.0, 6 (the later of the two scans of the day).

**The past survives a restart and an export** (§6, §13 with the Lead's ruling): every read above gives the same
answer after a restart, and after export, reset and import.

**"`POST /_test/import` also accepts a document exported by the stage-2 service. Its releases require nothing,
every package keeps its ecosystem, and the quarter continues from where the export left it. A response
completed before the export is repeated exactly as it was."** (fixture: a quarter up to day 4 played on the
stage-2 service, `stage-3/tests/fixtures/stage2-export.json`)
- After the import the three reads give what the stage-2 service gave, with `via` added: each exposure's `via`
  is its own package, since nothing requires anything. `heron libz 2.1.0` is `already_released` (released as
  `2.1`), `heron libz 2` is `already_yanked`.
- A request on day 3 is `stale_time`; a plan for day 4 is `already_planned`; the plan of day 5 moves d1 to
  `heron libz 2.1` (2.0 is yanked, d2 is frozen). A release with `requires` is accepted from then on.
- Each of the 16 recorded requests, sent again with its key, gets the stage-2 answer byte for byte: the release
  record without `requires`, the exposure in a scan answer without `via`. Also after a restart.

**"After such an import, `as_of` must also be at least the highest `day` the document records; earlier is
`422 validation_failed`"**
- The document's day is 4. `as_of=0` and `as_of=3`: 422 on all three reads; `as_of=4`: the present.
  After a scan on day 6, `as_of=4` and `as_of=5` show the fleet as the export left it, `as_of=3` is still 422.
- The floor travels: after this service's own export and import, `as_of=3` is still 422.
- A stage-1 export of day 2 (the Lead's ruling): `as_of=1` is 422, `as_of=2` the present.

### Stage 3 group 3 — the tool and the reads of the past at full volume (measured 21 Dec, 00:52 to 01:04 machine clock)

`python tools/loss.py --world 3 --seeds 1 --port <own> --start "python -m app" --cwd stage-3`, default policy,
one run at a time, nothing else of mine running:

| profile | size | loss | calls | slowest answer | broken |
|---|---|---|---|---|---|
| standard | default | 212667055 | 9553 | 0.101 s | 0 |
| shared | default | 319962842 | 9722 | 0.134 s | 0 |
| staggered | default | 314823662 | 9615 | 0.172 s | 0 |
| standard | largest | 946213011 | 25059 | 0.547 s | 0 |

Reads of the past on the state the largest standard quarter left (300 deployments, day 179, 10149 open; the
service started on a copy of the data folder the stopped service left, so this is also the past after a restart):
- alone: the summary of a day read for the first time 0.014 to 0.039 s (slowest of all 179 days 0.083 s), read
  again 0.002 s; `GET /exposures?limit=500&as_of=` 0.005 to 0.028 s; a deployment 0.001 to 0.009 s.
- 50 in flight (49 readers, each on a different earlier day and one of the four kinds of read, and one
  `POST /plans`): slowest read 0.471 s, slowest plan 0.437 s (slots 1000), 1311 reads, none over 1 s, all 200.
- Before the summary's figures were kept per day (they were worked out again whenever a day fell out of the
  eight kept): slowest read 0.720 s, slowest plan 0.688 s in the same run. A day below the highest accepted one
  cannot change, so its five figures are kept for good (`state.sums`).
- Hard kill (01:05): a short quarter played on `python -m app`, every day 0..6 read on the three reads, the
  process killed, started again on the same folder: the 35 answers are identical. In the container
  (`docker build --network none`, `docker run --network none`): `as_of` reads answer, and again after
  `docker kill` and `docker start`.
- `python tests/stage-3/local.py --src stage-3` (00:52): 115 run, OK. `python tests/stage-2/local.py --src stage-3`
  (01:06): 127 run, 16 failed, 4 skipped, the same 16 as before group 3, each on `requires` or `via`.

### Stage 3 — POST /plans with 50 in flight went past 0.8 s (Reviewer's early notice c9873f1; 21 Dec, 01:05 on)

The Reviewer's burst: on a copy of the state before a simulator plan (world_3 standard, largest, seed 1),
6 x `POST /plans {"day": d, "slots": 1000}`, 22 x `GET /summary`, 22 x `GET /exposures?limit=500` at once.
At 30af77d: up to 0.858 s (day 156), and 1.273 s on day 179 in the Reviewer's later run (550ecfc).

Where the time went (my own saved states of days 96 to 168, scratch scripts outside the repo):

1. The finish after the clock. A plan that waits behind 44 reads uses up its planning clock; the finish is
   stage 3's completion for rules 3 and 4 (walks and sets) and took as long as the starting policy itself:
   day 156, slots 1000, in-process 0.312 s default, 0.377 s baseline, 0.326 to 0.477 s when cut short at once.
   Slice 1 (6431777): rule 3's checks cheaper, same plans. No copy of what a deployment runs per check
   (`Board.holds`), the requirements on a package indexed once per plan (`Board.required_by`), a walk tries
   again only the rows a requirement ties to the upgraded package (`Board.near`), `add_set` keeps a queue
   of rows. Day 156: default 0.197 s, baseline 0.205 s, cut short 0.234 s; day 108 baseline 0.200 -> 0.141 s.
2. The larger one: the state a reset or an import replaces was freed late. It stayed alive through the
   tables the ways keep per state (`policy_common._CACHE`, `policy_guard._KEPT`), the days read lately
   (`state.past`, each Day names its state) and two functions in rule 3's search that name each other
   (`closing_set`: `mend` and `step`, and through them the Board and its state). The collector then freed
   it inside some later answer: its log showed one pass of 0.467 s that freed 229 145 objects in the middle
   of a burst, and one of 0.414 s. A pass over a live full state costs 0.055 s; it is the freeing that costs.
   Slice 2 (bc604da): `Service.replace_state` drops every name of the old state (`planner.forget`,
   `state.past.clear()`) and runs the collector once before the reset or import answers; `closing_set`
   leaves no ring. `tests/test_s3_let_go.py` holds it (fails without `planner.forget`).

The simulator replaces the state only at the start of a play, so its own measure was not touched by cause 2;
a check that imports a state before each burst was. Cause 1 touches any plan that waits.

Measured after slice 2 (one run at a time, from source, machine clock 01:24 to 01:34):

| state | bursts | slowest answer | slowest before |
|---|---|---|---|
| day 108, slots 1000 | 6 | 0.309 s | 0.813 s (Reviewer) |
| day 144, slots 1000 | 6 | 0.478 s | |
| day 156, slots 1000 | 8 + 12 | 0.643 s, 0.611 s | 0.858 s (Reviewer), 0.941 s (mine, after slice 1) |
| day 168, slots 1000 | 6 | 0.400 s | |
| the Reviewer's `rev_time_w3.py ... standard 1 12`, days 0 to 168, both bursts | 30 | 0.389 s | 0.858 s |

Every plan in these bursts was the full one (862 upgrades on day 156; before, a burst that hit the late
freeing was also cut short, 844). Plans as at 915336e: same plan on days 108 and 156 at slots 1000.

The late days, where the Reviewer saw 1.273 s (states saved by my own play, 01:35 to 01:39; the tool's
slowest answer in that play to day 179 was 0.524 s):

| state | bursts | slowest answer | slowest before |
|---|---|---|---|
| days 170, 173, 175, 177, 178, 179, slots 1000, a fresh service per day | 6 each | 0.426, 0.382, 0.354, 0.446, 0.340, 0.460 s | |
| the Reviewer's `rev_burst_files.py` on the same six states, one service, both bursts | 12 | 0.427 s (day 177) | 1.273 s (day 179), 0.578 s on its repeat |

Checks on bc604da (01:41 to 01:46): `python tests/stage-3/local.py --src stage-3` 115 run, OK; the same with
`PLAN_POLICY=baseline` 115 run, OK; `python tests/stage-2/local.py --src stage-3` 127 run, 16 failed, 4 skipped,
the same 16 names as before; own tests 111 pass; `python tools/loss.py --world 3 --profile standard --seeds 1
--size default`: loss 212667055 (as at 915336e), 9553 calls, slowest answer 0.091 s, broken 0; container
`docker build --network none`, `docker run --network none`: reset, release, plan, `as_of` read, export,
import and a second reset answer.

Not done, and why: no memo of identical reads. The burst sends 22 equal reads of each kind, so a memo
would shorten it, but the text names no such pattern and the gain would be the burst's own shape.
The clock share stays at a half: with the finish now at 0.23 s a plan that is cut short still ends in time.

## Stage 3, improvement step on the plan policy — the plan (written 21 Dec 01:50, before the gate; no code yet)

The step starts when the Lead reports the gate (90 minutes; I write down the clock then and before each way).

**Where it starts.** The starting version is the stage-3 "A starting policy", `PLAN_POLICY=baseline`, as at
234c93a (code bc604da); it stays behind that setting. The default today is stage 2's `ride` passed through
`policy_start.settle`. Starting figures (Spec Tester, bc92c2b, tools/loss.py, world_3, default size, seeds 1-3):
default 2,117,304,680 against baseline 2,306,178,349, 0.918 over all (standard 0.881, shared 0.916, staggered
0.945). In world_2 the same way stood at 0.37 of its baseline, so most of what it gained is not reached under the
new rules 3 and 4. My guess, to be checked first and not yet a finding: what `ride` proposes and rule 3 refuses is
left to the finish, which works in the starting policy's order, and sets take several slots for one exposure
in list order.

**First, where the loss comes from** (before any way): the baseline played with tools/loss.py on one quarter of
each kind (standard, shared, staggered), the open weight at each plan sorted by my own script outside the repo
into: outside its windows; in a window and closable by one upgrade, no slot left; closable only by a set (how many
upgrades, and whether the day's slots could hold it); a version closes it but rule 3 allows none and no set
exists; no release closes it; frozen; closed by the plan. The shares go into these notes; the ways aim at the
larger ones first, so their order below can change.

**The ways** (different in kind; each keeps rules 3 and 4 because it only proposes, and `settle` adds what rule 3
allows and then walks and adds sets until none is left, as the starting policy does):

| way | kind | what it does | rests on (stage-3 text) |
|---|---|---|---|
| 1 `fit` | weighs each choice by what it gains against what it uses | the gain-per-slot choice of stage 2 looks only at versions rule 3 allows for that deployment, so a refused proposal is replaced by the best allowed one, not by the oldest in list order | "an upgrade is added only when rule 3 allows it to be added to the plan"; rule 3 "every requirement of an upgraded package holds, and so does every requirement on an upgraded package" |
| 2 `bundle` | chooses together what only works together | a set of one deployment competes for slots as one choice: all the weight it closes against the slots it takes; the same versions for every deployment the set fits, since a shared package version takes one slot together; among the sets that close an exposure, the one that gains most per slot, not only the one with the fewest upgrades | rule 4 "set of upgrades of one deployment, which rule 3 allows to be added to the plan together"; the example "moving both clients to `2.0.0` and `libz` to `1.1.0` together closes the exposure" |
| 3 `bridge` | looks further ahead than the step in hand | where a set does not fit the slots of the day, move today the part rule 3 allows alone (a client to a release that works with both the old and the fixed version), so the rest fits a later window; and among allowed versions prefer one that keeps the deployment's other exposures closable | "With two slots no set fits, and the exposure may stay open"; "Moving to the also released `libz 2.0.0` would break the worker's requirement"; "A deployment's upgrades on one day are carried out at the same time" |
| 4 `whole` | holds a choice back when waiting gains more | a deployment's upgrades of the day are decided together: a single upgrade is held back when it would shut out a heavier set of the same deployment in this plan (a set holds no package the plan already moves) | rule 4 "added to the plan"; my group 2 example with d3 moved to `libz 2.0.0` |
| 5 `wager`, `guard` on world_3 | counts what is likely to come; what a scarce thing is worth later | the two stage-2 ways as they are, measured under the new rules (they exist behind `PLAN_POLICY`) | stage 1 §11 "10 if the advisory is exploited"; stage 2 "take one slot together" |
| 6 rides for sets | puts to use what the starting version leaves unused | deployments with nothing open ride on versions a set already pays for, when rule 3 allows it and it opens nothing | "take one slot together, on however many deployments"; rule 3 |

**Measuring.** Each way: `tools/loss.py --world 3`, profiles standard, shared, staggered, seeds 1-3, default
size, beside the baseline and the default of today; lawful by `tools/judge_w3.py` (no breach) and tests/stage-3
under both policies. After three ways I go on from the best, one change at a time. Before the box ends the two
best are measured on seeds 4-6 of every profile, not used before, and the better total is kept. A way is kept only
when its number is lower and every test passes; if none is, the default stays, with at least three ways measured.

**Time.** Every way plans against the clock that exists (`PLAN_CLOCK_SHARE`, a half): the improving work stops
there and `settle` finishes quickly. Before handing in: answer times with the tool at default size on two
quarters of each profile, on one largest quarter of the slowest profile, once with the clock at 0, and the
50-in-flight burst at slots 1000; a fifth of the second stays spare (today: 0.643 s at worst in the burst, plan
alone 0.20 s on day 156). A set search for many deployments is the part that can cost time; it gets a count limit
as `closing_set` has and is measured at the largest size before anything else is added to it.

**Not in the product:** no figure from the tool's code; a quantity the text does not give (how often a set is
needed, what a window's slots usually are) comes only from the service's own records while it runs.

### Stage 3 — where the starting policy's loss comes from (measured 21 Dec, 01:53 to 01:57; on 234c93a, no code change)

How: `scratch-builder/breakdown_s3.py <port> <profile> <seed> <out.json>` (outside the repo) plays one quarter
with `tools/loss.py`'s play on the service started with `PLAN_POLICY=baseline`. Before each `POST /plans` of the
tool it takes `GET /_test/export`, restores it in its own process with the product's modules (read only) and puts
every open exposure's weight of that day (stage-1 §11) into one situation. "One upgrade" = a version that closes
it and that rule 3 allows on an empty plan; "a set" = none alone, `closing_set` on an empty plan finds one.
Default size, seed 1, one quarter per profile, 90 plans each. The loss of each play is the baseline's known one
(standard 226395759, shared 323625810, staggered 316092810).

| situation of an open exposure on the day of a plan | standard | shared | staggered |
|---|---|---|---|
| **share of the weight that stays open after the plan** | | | |
| deployment outside its windows that day, a release closes it | 65.1 % | 70.6 % | 69.5 % |
| in a window, only a set would close it, every slot taken | 26.5 % | 23.6 % | 25.2 % |
| — of that: set of 2 / 3 / 4 / 5 upgrades | 11.9 / 9.2 / 4.6 / 0.7 | 7.3 / 13.7 / 2.1 / 0.5 | 7.5 / 14.8 / 2.5 / 0.5 |
| in a window, one upgrade would close it, every slot taken | 5.8 % | 3.9 % | 3.5 % |
| outside its windows, no release closes it | 1.2 % | 0.9 % | 0.9 % |
| in a window, no release closes it | 0.7 % | 0.4 % | 0.4 % |
| in a window, a release closes it, rule 3 allows no upgrade and no set | 0.6 % | 0.4 % | 0.4 % |
| frozen that day | 0.2 % | 0.2 % | 0.1 % |
| in a window, closable, a slot free (rule 4 would be broken) | 0.0 % (3 rows) | 0.0 % (47 rows) | 0.0 % (7 rows) |
| **share of all open weight at plan time** | | | |
| closed by the plan with one upgrade | 2.3 % | 1.7 % | 1.7 % |
| closed by the plan with a set | 0.1 % | 0.1 % | 0.1 % |
| **slots over the quarter** | | | |
| slots given / taken; plans with every slot taken | 1320 / 1299; 88 of 90 | 1320 / 1252; 80 of 90 | 1320 / 1296; 87 of 90 |
| upgrades; of them plain (a slot each) | 3269; 933 | 3184; 915 | 3335; 963 |

What it says:

- A plan can touch about a third of the open weight on its day; the rest waits for its deployment's window.
  That part is not lost to the policy on that day, but it is the weight that arrives at each window, so what a
  window's plan leaves is paid for seven or more days. The slots are the scarce thing: 80 to 88 of 90 plans end
  with every slot taken.
- **Of what a plan could have closed and left, four fifths to seven eighths need a set** (23.6 to 26.5 points
  against 3.5 to 5.8 for single upgrades), and the plan closes almost none of it: 0.1 % of the weight is closed
  with a set against 1.7 to 2.3 % with single upgrades. The text's policy adds a set only "when a walk adds
  nothing", and with slots short the walks take every slot first. An exposure that waits for a set weighs about
  five times one that waits for a single upgrade (same number of rows, 61 224 against 61 820 on standard). Sets
  are small: two or three upgrades hold 21 of the 26.5 points on standard, 21 of 23.6 on shared.
- The single upgrades left for want of a slot are 3.5 to 5.8 %; what no plan can close (no release, rule 3
  allows nothing, frozen) is under 3 % together.
- The rows "a slot free" are too few to weigh (under 0.05 %); they sit in plans the tool asked for with slots
  left over and were not looked at one by one.

So the ways aim in this order: `bundle` (a set weighed by the weight it closes per slot against single
upgrades, sets of two and three first), then `whole` and rides for sets (a set whose upgrades share slots already
taken costs less), then `fit` for the single upgrades; `bridge` and the ways for what is outside the windows
come after. The guess in the plan above is confirmed in its second half (sets wait behind single upgrades).

Not checked: the script's row-by-row comparison of its plan with the service's answer reported "differs" on
every day, because the answer's rows carry more fields than the planner's (`shown(u)` in handlers/plans.py); the
equal loss figures are the evidence that the play was the baseline. One seed per profile only. The Spec
Tester's `--breakdown` of `tools/loss.py` (not committed yet at 01:57) has not been run beside this.

**Beside it, the Spec Tester's `tools/loss.py --breakdown` (4a833a1)** on the same play, run 21 Dec 01:58
(`PLAN_POLICY=baseline`, standard, seed 1, default size; loss 226395759, parts add up, nothing broken, slowest
answer 0.134 s): 86.5 % of the loss is on packages required by another package, 13.4 % on top-level ones;
68.0 % is on plain packages (a slot each), 32 % on wren, heron and crane together; 69.0 % is overdue (36.1 %
exploited and overdue, 32.9 % overdue alone), 23.4 % plain open; 61.4 % is severity 90 to 100; 48.7 % has been
open over 30 days and 40.5 % for 8 to 30 days; the loss per 15 days grows from 1.8 % to 27.1 % of the quarter.
Read with the table above: the loss is a backlog that grows, of exposures on required packages that single
upgrades do not close and that wait behind them until they are overdue. That points the same way: sets first,
and among sets those that close overdue and exploited weight per slot; plain packages cannot share a slot, so
rides help only the 32 %.

## Stage 3, improvement step — the run (Lead's go c964fdc3; clock 21 Dec 02:24 at the start, box ends 03:54)

Starting version: `PLAN_POLICY=baseline`, the stage-3 "A starting policy", as at 234c93a (code bc604da); it can
be rebuilt from that commit. The default at the start is `ride` through `settle` (0.918 of the baseline).
Measured with `python tools/check_candidate.py --src stage-3 --policy <way> --jobs 4` (tests/stage-3, the plan
judge, tools/loss.py on seeds 1-3 of standard, shared, staggered, default size).

- 02:24 ways 5 (`wager`, `guard`, as they stand since stage 2) put to the checker.
- 02:26 ways 1 and 2 written in `app/policy_bundle.py`, behind `PLAN_POLICY=fit` and `PLAN_POLICY=bundle`; the
  default is unchanged. `fit`: for a package a requirement ties to another, the version weighed is the allowed
  one worth most. `bundle`: besides, a set of one deployment is one choice, weighed per slot against the single
  ones. Both add every upgrade through the starting policy's Build and end with its walks and sets (rule 4).
  First look on a saved largest state (day 108, 14 slots): baseline 16 upgrades in 0.06 s, ride 41 in 0.12 s,
  fit 55 in 0.14 s, bundle 52 in 0.66 s — bundle's set search is too slow at that size and needs a bound.

- 02:37 measured so far (tools/check_candidate.py, seeds 1-3, default size, 8 quarters each because
  staggered 3 did not finish under load; three checkers ran at once, so parts 1/2/2b were stopped
  by the checker's own time limit and are not results):
  - way `wager` (counts what is likely to come): total 1912630109 = 0.9967 of the default `ride`. Dropped: no real gain.
  - way `guard` (holds a choice back): total 1924558208 = 1.0029 of the default. Dropped: worse.
  - way `bundle`, first version (every set looked for up front on the empty board): on the 5 quarters
    that finished 0.32 to 0.53 of the starting policy (standard 2 99982625, standard 3 63401961,
    shared 2 116132944, shared 3 79032753, staggered 1 103617620), but 3 quarters broke on plan
    answers over 1 s and the Reviewer's state (staggered largest day 169, slots 1000) took 1.229 s
    alone against 0.100 s for the starting policy. Profile: 421 calls of closing_set on the empty
    board, 11 ms each. Dropped in that form.
  - `bundle`, second version (this commit): a set is looked for only when its exposure's turn comes
    in the order of weight per slot, on the plan as it stands, and only up to PLAN_SET_MOST = 3
    upgrades (the size of the text's example "moving both clients to `2.0.0` and `libz` to `1.1.0`
    together"); larger sets stay with the starting policy's finish. Alone: day 169 slots 1000
    0.278 s (was 1.229), slots 18 0.153 s; standard day 108 slots 14 0.118 s (was 0.66), day 156 0.144 s.
    rule3.Board.closing_set got the optional bound `most`; without it the search is the old one.

- 02:48 checker results (tools/check_candidate.py, seeds 1-3, all 9 quarters, one checker at a time, from a copy):
  - way `bundle` second version (6c42ab4, first guess for a set half of its exposure's own weight):
    tests/stage-3 127 pass under bundle and baseline; judge_w3 seed 1 0 breaches; 12 small quarters 0
    breaches; loss total 1036185980 = **0.4493** of the starting policy, 0.4894 of bc604da's default;
    standard 0.5746, shared 0.4123, staggered 0.4044; slowest answer 0.353 s.
  - way `fit` (allowed versions only, no sets): all parts pass; loss total 1818338138 = **0.7885** of the
    starting policy, 0.8588 of the default; standard 0.7131, shared 0.7967, staggered 0.8302; slowest 0.180 s.
  - The bound on the set size changes nothing (PLAN_SET_MOST 3, 4, 5, 9 give the same plans on the saved
    days); the order does. `bundle` with the first guess equal to the exposure's own weight
    (PLAN_SET_GUESS=1), loss part only: total 965214665 = **0.4185** of the starting policy; standard
    0.5303, shared 0.3906, staggered 0.3731; slowest answer 0.619 s with 9 quarters at once.
  - Shortcut added: when the way `ride` leaves a slot free and the starting policy's finish still leaves
    one, that plan is returned (slots are not scarce, nothing to order). Day 169 slots 1000: 0.110 s alone,
    the same plan as `ride` (0.090 s). Burst of 50 on that state while a checker ran: before the shortcut
    0.390-0.458 s over 5 bursts, `ride` 0.250-0.296 s over 3.

- 02:55 the order of sets, loss part of the checker (seeds 1-3, 9 quarters at once):
  - first guess 3 times the exposure's own weight, clock 0.3: total 924393044 = **0.4008** of the starting policy; slowest 0.517 s.
  - every set looked for before any single choice is taken, heaviest exposure first, as long as the
    clock allows, each then weighed exactly; clock 0.3: total 892918530 = **0.3872** of the starting
    policy (0.4217 of the default); standard 0.4882, shared 0.3649, staggered 0.3431; slowest 0.555 s.
    Kept as the form of `bundle` (PLAN_SET_GUESS unset).
  - Alone, a plan that uses its clock up answers in the clock's share plus about 0.05 s: 0.28-0.30 s
    at share 0.25, 0.53-0.55 s at share 0.5 (days 108, 156 standard largest, day 169 staggered
    largest with 18 slots). The default share is now 0.25 (the lowest the seat's rules allow).
  - The clock now counts the calls waiting behind the plan (app/load.py): their number times the
    running mean of a read's time, both from the service's own running, is taken off the time
    left. With the clock out before the way starts the plan is the starting policy's.
  - DEFAULT is now `bundle`. Own tests: 137 pass (tests/test_s3_bundle.py new).

### 03:26 — the table of ways (loss as a share of the starting policy, world 3, default size)

Starting policy: `PLAN_POLICY=baseline` (figures bc92c2b). Tool: `tools/check_candidate.py --parts loss`
(seeds 1-3) and the same with `--seeds 4-6`, inputs no seat had used.

| way | rests on (stage 3 "Plans") | seeds 1-3 | seeds 4-6 | kept |
|---|---|---|---|---|
| baseline, the starting policy | "A starting policy" | 1.000 (2306178349) | 1.000 (1970897181) | behind PLAN_POLICY=baseline |
| ride (default until f1d17c5) | stage 2 ways, finished the starting policy's way | 0.918 (2117304680) | not run | behind PLAN_POLICY=ride |
| wager (count what is likely to come) | rule 4 "no further upgrade ... can be added" | 0.9967 of ride on 8 quarters | - | dropped |
| guard (hold a slot back) | rule 4 | 1.0029 of ride on 8 quarters | - | dropped: rule 4 leaves no slot to hold |
| fit (weigh the version rule 3 allows) | rule 3 "every requirement of an upgraded package holds" | 0.7885 (1818338138), slowest 0.180 s | 0.7388 (1456156183) | second best, PLAN_POLICY=fit |
| bundle v1 (all sets up front on the empty board) | rule 4 "set of upgrades of one deployment" | 0.32-0.53 on 5 quarters, 3 quarters late (1.229 s on day 169) | - | dropped in that form |
| bundle lazy, first guess own/2 (6c42ab4) | same | 0.4493 (1036185980), slowest 0.353 s | - | superseded |
| bundle, first guess 1 | same | 0.4185 (965214665) | - | superseded |
| bundle, first guess 3, clock 0.3 | same | 0.4008 (924393044) | - | superseded |
| bundle, sets first, clock 0.3 | same | 0.3872 (892918530) | - | superseded by the clock change only |
| **bundle, sets first, clock 0.25, waiting calls counted (f1d17c5)** | same | Spec Tester under load: 0.4149 (one quarter late, see below) | **0.3094** (609803820), slowest 0.379 s | **default** |

Seeds 4-6 by profile, bundle / starting policy: standard 188932524 / 484382615 = 0.3900; shared
220692594 / 754981825 = 0.2923; staggered 200178702 / 731532341 = 0.2736. By quarter
(baseline / fit / bundle): standard 4: 169989770 / 93334036 / 41284494; 5: 183021218 / 127529821 /
90815944; 6: 131371627 / 87142900 / 56832086; shared 4: 284214587 / 202233332 / 50468388; 5:
258996195 / 204737256 / 110961097; 6: 211771043 / 163021550 / 59263109; staggered 4: 278341599 /
206866861 / 47633798; 5: 250955275 / 207738704 / 96902425; 6: 202235467 / 163551323 / 55642479.
The two that measured best, bundle and fit, on the three unseen seeds of every profile: bundle
wins every one of the nine quarters.

**How much the loss moves from run to run.** The plan depends on the clock, so a quarter's loss is
not one number. Two runs of seeds 4-6 on the six quarters both finished: 0 % (standard 4, shared 4
identical), 0.2 % (standard 5: 90635407 / 90815944; shared 5: 111199654 / 110961097), 1.5-1.6 %
(standard 6: 55977070 / 56832086; staggered 4: 48411495 / 47633798). Under heavy machine load the
clock cuts earlier and the loss rises: seeds 1-3 at clock 0.3 against clock 0.25 under load:
standard +1.9 %, shared +5.2 %, one quarter (shared 2) +10 %; the Spec Tester's loaded run of
f1d17c5 gave 0.4149 of the starting policy against 0.3872 here. In every run measured the worst
quarter of bundle stays far below fit and the starting policy.

**Answer times of f1d17c5.** tools/loss.py, default size, one run at a time, nothing else of mine
running: standard seed 1 slowest 0.317 s (loss 108862606, 9276 calls); shared seed 1 0.345 s
(128758409); staggered seed 1 0.328 s (114855918, 9665 calls); no broken rule reported. The second
seeds were cut by my own 140 s command limit (a quarter takes 100 s), not by the product. Bursts
of 50 on the Reviewer's staggered day 169 state (6 plans, 22 summaries, 22 exposure pages) while a
checker loaded the machine: slots 1000: 0.346, 0.363, 0.273, 0.484, 0.381, 0.415, 0.262, 0.289 s
(worst 0.484 of 8); slots 18: worst 0.322 of 5. Alone, day 169 slots 1000 plans in 0.106 s (the
day's slots are not scarce, so the plan is the one of 234c93a). In checker runs under heavy load
the slowest answers seen were 0.691 s and 0.752 s; the Spec Tester, with 14 runs of its own and
18 processes of mine at once, saw 0.995 s and one plan over 1 s (shared seed 2 day 85; alone the
same quarter 0.588 s under 7 runs).

**Where a late plan comes from.** The clock stops only the improving work. Before it the day's
tables are built, and after it the plan is finished the starting policy's way; neither is cut,
and both stretch with the machine's load. Next: the clock takes the time that part took in the
last plans (from the service's own records) off the time left, so a slow machine gets less
improving work, and none when that part alone uses half the answer time.

Not tried: keeping the sets found from one day to the next; answering reads while a plan is
worked out; a largest quarter under bundle with the tool (not run: one takes several minutes).

### 03:40 — the late plan under load (send-back of f1d17c5, DECISIONS 2dfe35c), and the version handed in

- 5e7fbe7: the clock takes the part of a plan it cannot cut (tables before, the starting policy's
  finish after), as timed in the last five plans (app/load.py), off the time left; the answer aims
  at half the answer time (PLAN_ANSWER_SHARE). Loss part, seeds 1-3, six runs at once: total
  898885614 = **0.3898** of the starting policy, 0 broke, but slowest answer **0.978 s** (standard
  seed 2) and 0.717 s (standard seed 1) while another seat's work also ran; the other seven
  quarters 0.185-0.432 s. The same quarter alone (tools/loss.py, standard seed 2): slowest
  0.365 s, loss 105539853. So the repair was not enough.
- Where the time went: on the standard profile the day's slots are often nearly not scarce. The
  plan was then finished the starting policy's way once to see whether a slot stays free, and when
  none did, thrown away and built again with a second finish. Neither finish is cut by the clock.
- e5cd156: when the clock is out after that first finish, that plan is the answer (a full plan,
  the way `ride`, every rule kept); its time counts as the uncut part. Loss part, seeds 1-3, six
  runs at once: total 894070258 = **0.3877** of the starting policy (0.4223 of the default before
  the step), 0 broke, slowest answer **0.376 s**; standard 0.4863, shared 0.3656, staggered 0.3449;
  by quarter the slowest answers were standard 0.322 / 0.357 / 0.221, shared 0.376 / 0.330 / 0.291,
  staggered 0.359 / 0.295 / 0.190 s.
- Run-to-run on seeds 1-3 between 5e7fbe7 and e5cd156 (same plans unless the clock cuts
  differently): total 0.5 %, by quarter 0 % (staggered 3, identical) to 1.6 % (shared 1).
- The plan still depends on the clock and so on the machine's speed (DECISIONS, Builder line):
  the seat's rules ask for a clock, and a clock-bound answer is not one fixed result. What was
  done about it: the cut now follows the service's own records, so a slow machine falls back in
  steps (less improving work, then the way `ride`, then the starting policy) instead of answering
  late.

Not measured on e5cd156 in this step: a largest quarter with the tool; a default-size quarter with
PLAN_CLOCK_SHARE=0 with the tool (own test covers the plan being full); bursts of 50 on day 169
(measured on f1d17c5: worst 0.484 s of 8 under load; that day's plan takes the same path in
e5cd156); the container build; seeds 4-6 on e5cd156 (measured on f1d17c5: 0.3094).

### 03:44 — the version handed in: e5cd156 (default `bundle`), measured

- `python tools/check_candidate.py --src <copy of e5cd156> --parts tests,judge --jobs 6`: PASS.
  tests/stage-3 127 of 127 with no setting and 127 of 127 under PLAN_POLICY=baseline; judge_w3
  seed 1: 3 full quarters, 270 plans, 0 breaches; 12 small quarters, 405 plans, 0 breaches.
- Same with `--parts loss --jobs 6`: PASS, 0.3877 of the starting policy, 0 broke, slowest 0.376 s.
- Bursts of 50 on the Reviewer's staggered day 169 state, slots 1000, nothing else of mine
  running: 0.336, 0.283, 0.364, 0.320, 0.365, 0.304, 0.348, 0.348 s (worst 0.365 of 8).
  Under a nine-run checker on f1d17c5: worst 0.484 of 8.
- Clock set to stop at once (`PLAN_CLOCK_SHARE=0`), tools/loss.py standard seed 1 default size:
  loss 226395759, the starting policy's own figure for that quarter; slowest answer 0.076 s; no
  broken rule.
- Own tests: 150 pass. The time box ended at 03:50: no new way after this.
- Left unmeasured: a largest quarter with the tool; bursts on the largest quarter of the standard
  and shared profiles on e5cd156; seeds 4-6 on e5cd156; the container build of this commit.

## Stage 4 — group 1, "Amendments and withdrawals" and "Exploits found late" (handed over 21 Dec 04:31)

My own examples, from the stage-4 text alone. Fleet: d1 runs libz 1.0.0 from a scan on day 4; A1 on libz,
ranges [1.0.0, 1.2.0), severity 75, published on day 3.

| rule (sentence of the text) | example | answer |
|---|---|---|
| "The advisory record ... always carries `amended_day` ... and `withdrawn_day` (or `null`)" | GET /advisories/A1 before any change | both `null`, beside the §7 fields |
| "An amendment carries `day` and at least one of `ranges` and `severity`, each as in §7" | amendments `{"day": 12, "ranges": [1.0.0, 1.3.0), "severity": 85}` | 200, record with the new ranges, severity 85, `amended_day` 12 |
| the same | `{"day": 12, "severity": 10}`; `{"day": 12, "ranges": [..]}` | 200 each; the field left out keeps its value |
| the same | `{"day": 12}`; severity 101, "85", true; ranges `[]`, 11 ranges, introduced not older than fixed; a `likelihood` or `package` field | 422 `validation_failed` |
| "From then on, the advisory has the new values" | d1 on 1.0.0 (open since 4), d2 on 1.2.0 (not exposed); amendment on day 12 to [1.1.0, 1.3.0) | d1's exposure closes on day 12; d2's opens with `opened_day` 12 |
| the same, with rule 5 as restated ("the advisory's `severity` on the day read") | severity 75 -> 95 on day 12, exposure open since 4 | `opened_day` stays 4, `fix_by` 34 -> 11, `overdue` true on day 12 |
| "the day of its last amendment" | amendments on days 12 and 15 | `amended_day` 15 |
| "A withdrawal carries `day` only" | `{"day": 14}`; `{"day": 14, "severity": 3}`; `{}` | 200 with `withdrawn_day` 14; 422; 422 |
| "From then on, the advisory exposes nothing" | d1 open on A1, withdrawal on day 14, then d2 scans libz 1.1.0 on day 15 | d1's exposure closes on day 14, d2's never opens, `open_exposures` 0, a plan lists nothing |
| "Amending, withdrawing or flagging (§7) a withdrawn advisory is `409 withdrawn`" | after the withdrawal: amendment, withdrawal, flag, flag with `since` | 409 `withdrawn` each; a body that is wrong in itself is still 422 (§4: the body before the state) |
| "Both take an `Idempotency-Key` as in §12" | the amendment of day 12 sent again with its key after another amendment on day 14 | the first answer again, record unchanged (severity and `amended_day` of day 14); the same key with another body is 409 `idempotency_key_reuse`; a withdrawal repeated with its key is the 200 again, not 409 `withdrawn`; no key is 422 |
| feed only, known advisory (§4, §5) | ops or a team; advisory `nope` | 403; 404, also with a wrong body |
| "A flag may carry `since` ... an integer from 0 to the flag's `day`" | flag `{"day": 30, "since": 24}` | 200, `exploited_day` 24 |
| "Anything else is `422 validation_failed`" | since 31, -1, "24", 24.0, null, true | 422, nothing flagged |
| "A `since` earlier than the advisory's `published_day` is `409 before_publication`" | since 2 (published 3); since 3 | 409, nothing flagged; 200 with `exploited_day` 3 |
| "without it, the flag's `day`, as in §7" | flag `{"day": 30}` | `exploited_day` 30 |

Choices the text leaves open (each one line in DECISIONS.md):

1. Order of the 409s on a flag: `withdrawn`, then `already_exploited`, then `before_publication`.
2. An amendment that repeats the values the advisory has is accepted and moves `amended_day`.
3. A withdrawn advisory's record keeps its last `ranges` and `severity` (the text says only what it exposes).
4. An exposure that holds under the old and the new ranges goes on with its `opened_day`; only its `fix_by`
   follows the new severity. One the new ranges no longer cover closes on the amendment's day.
5. The `ranges` of an amendment are read in the advisory's own ecosystem (the package is not part of an amendment).
6. A flag with `since` changes what earlier days show: read again, days from `since` on show the exposure
   exploited ("Reading the past shows each day as it is known now"). Group 2 does the same for late scans.

Left for group 2: the values an advisory had on an earlier day (`as_of` before an amendment still reads the
values of now), `fix_by` of closed exposures by the severity on the day read, moments within one day.
Left for group 3: the stored and exported formats still carry the stage-3 names.

Code: `app/handlers/amend.py` (the two calls), `app/handlers/feed.py` (`since`, `standing`, the record),
`app/state.py` (`_op_amendment`, `_op_withdrawal`, `_covers_anew`; a withdrawn advisory is on no package's list
and has no ranges, so every reader of rule 2 sees it cover nothing), `app/exposures.py` (`after_amendment`),
`app/service.py` (`parse_in`: a body read with the path's record at hand), `app/policy_common.py` (the cover
table also goes when a range changes). Tests: `tests/test_s4_group1.py`, 18.

## Stage 4 — group 2, "Moments", rule 5 restated, "Late scans" (handed over 21 Dec 04:44)

My own examples, from the text alone. A1 on libz covers [1.0.0, 1.2.0), severity 75, published on day 3.

| Sentence of the text | Example | What I expect |
|---|---|---|
| "A scan's `day` may be up to 14 lower than the highest accepted `day`. Any lower is `409 stale_time`" | highest day 20; scans of day 6 and day 5 | 200; 409 `stale_time` |
| "Every other request keeps §3's rule" | highest day 20; a release and an amendment of day 19 | 409 `stale_time` each |
| "A scan with a lower `day` than another scan of the same deployment changes what that deployment runs only until the later scan" | d1 scans 1.0.0 on day 4 and 1.2.0 on day 10; on day 12 a scan of day 7 with 1.3.0 | d1 runs 1.2.0 now; `as_of=6` 1.0.0, `as_of=8` 1.3.0, `as_of=10` 1.2.0 |
| "`last_scan_day` is the highest `day` among the deployment's scans" | the same | 10 now and in the late scan's 200 (R4-a); 7 at `as_of=8` |
| "An exposure ... runs from the moment rule 2 starts to hold until the moment it stops" | the same | A1 open from day 4, not shown from `as_of=7` on (before the late scan `as_of=8` showed it open) |
| "Its `opened_day` is the day of its first moment" | d1 scans 1.3.0 on days 4 and 10; late scan of day 7 with 1.1.0 | `as_of=8`: A1 with `opened_day` 7, `fix_by` 37; `as_of=6` and `as_of=10`: nothing; nothing open now |
| the same, no later scan | d1 scans 1.2.0 on day 4; on day 12 a scan of day 9 with 1.0.0 | open now with `opened_day` 9, `fix_by` 39; `last_scan_day` 9 |
| the same, rule 2 never stops | 1.0.0 on days 4 and 10; late scan of day 7 with 1.1.0 | one exposure, `opened_day` 4, version 1.1.0 at `as_of=8` |
| the same, it stops and starts again | 1.0.0 on day 4; late scans of day 7 (1.3.0) and day 9 (1.0.0) | a new exposure with `opened_day` 9; `as_of=6` shows the one of day 4, `as_of=8` nothing |
| "It covers nothing before its publication or after its withdrawal" | A2 on [1.1.0, 1.2.0) published on day 8; late scan of day 6 with 1.1.0 | A1 from day 6, A2 from day 8 (not 6) |
| "An advisory has, at a moment, the `ranges` and `severity` of its last amendment up to that moment, or those it was published with" | A1 amended on day 8 to [1.2.0, 1.3.0), withdrawn on day 11; late scans of day 5 (1.0.0) and day 9 (1.2.0) | open on days 5–7 as published, closed on day 8, open on days 9–10 by the amended ranges, nothing from day 11 |
| "`fix_by` is its `opened_day` plus the days §9 gives for the advisory's `severity` on the day read: the highest accepted `day`, or `as_of`" | open from day 4 at severity 75; amended to 95 on day 12 | `as_of=9`: `fix_by` 34, not overdue, the summary of day 9 as before the amendment; `as_of=12` and now: `fix_by` 11, overdue (R4-g) |
| "'Reading the past' shows each day as it is known now, including what a late scan received afterwards says about it" | `GET /summary?as_of=8` before and after the late scan of day 7 | `open_exposures` 0, then 1 |
| R4-b | open from day 4, withdrawn on day 14 | `as_of=13` shows it, `as_of=14` does not |
| "Requests are ordered by `day`, and requests with the same `day` by the order the service accepted them" | every example with two late scans of one deployment; restart, export and import | the same answers after a restart and after an import of the export |

Choices the text leaves open (each one line in DECISIONS.md):

1. A late scan of day D stands after every request already accepted with day D or lower and before every
   request with a higher day: among requests of the same day the order of acceptance decides.
2. The 409 at 15 days back is checked where `stale_time` always is: after the body and a repeated key.
3. A late scan with no later scan of its deployment is what the deployment runs now.
4. Exposures a late scan shows never to have run (or to have ended earlier) are no longer shown on any day,
   and one that goes on through the late scan keeps its `opened_day`.
5. A scan kept by an earlier stage carries no number of acceptance; it counts as the first of its day.

How it is built: `state.seq` counts accepted changes; a scan is kept as `[day, changes, number]`, an
advisory's publication, amendments and withdrawal as `[day, number, ranges, severity]` (`app/advisory_log.py`).
A late scan (`app/late.py`) takes its place among the deployment's scans, the change list of the scan after it
is worked out again, and the deployment's exposures are walked again from that moment on through the scans and
the advisory entries after it. Days before the late scan are not touched. Past reads take `fix_by` and weight
from the severity of the day read (`app/past.py`). Tests: `tests/test_s4_group2.py`, 11.

Not covered by a test of mine: a late scan together with a freeze or yank, and a late scan that changes
`via` of a package brought in by a requirement on a past day (the same code path as an ordinary scan).

## Stage 4 — group 3, "Reading what was known", "Accepted risk", "Upgrades that fail", "Upgrades", the starting policy (handed over 21 Dec 04:56)

My own examples, from the text alone. A1 on libz covers [1.0.0, 1.2.0), severity 75, published on day 3;
d1 (team t1) scans libz 1.0.0 on day 4, so A1 is open on d1 from day 4 with `fix_by` 34.

| Sentence of the text | Example | What I expect |
|---|---|---|
| "`POST /acceptances` ... → 201 {"acceptance": {"deployment_id","advisory_id","from","until"}}" | ops, d1, A1, `until` 20, `day` 9 | 201, `from` 9, `until` 20 |
| "`until` is a day, at least `day`" | `until` 8 with `day` 9; `until` 9; `"20"`, 20.0, null, true, -1 | 422; 201; 422 each |
| "team (own deployments), ops" | t1 for d1; t1 for d2; feed, scanner | 201; 404 `not_found`; 403 |
| "An unknown deployment, or another team's to a team, is `404 not_found`" | deployment `nope`, as ops | 404 |
| "An advisory to which the deployment has no open exposure, including an unknown one, is `409 not_exposed`" | d2 (runs 1.2.0) and A1; d1 and `A-none` | 409 `not_exposed` each |
| R4-c | a bad body for an unknown deployment; a lower `day` for one; unknown deployment and unknown advisory | 422; 409 `stale_time`; 404 |
| "An acceptance is idempotent as in §12" | the same key and body twice; the same key, `until` 21 | the same 201, one acceptance; 409 `idempotency_key_reuse` |
| "`accepted_until`: the highest `until` among the acceptances covering the day read, or `null`" | acceptances 9..12 and 10..20; read now on day 11, at `as_of=9`, `as_of=8`, later on day 13 | 20; 12; null; 20 |
| "On a day it is accepted, an exposure is not `overdue` and its weight (§11) is 0" | day 40 (past `fix_by` 34), accepted 40..45; then day 46 | day 40: `overdue` false, summary `overdue` 0 and `risk` 0 (1875 before); day 46: overdue again, 1875 |
| R4-d | accepted 9..30; a scan closes it on day 12, a scan opens it again on day 15 | the new exposure has `accepted_until` 30 |
| "Rule 4 does not count an exposure accepted on the plan's day"; "The policy of stage 3 applies, with every open exposure accepted on the plan's day left off the list" | d1 and d2 both open on A1, d1 accepted over day 9; plan of day 9 with slots to spare, baseline and default | only d2 is upgraded |
| "`known` together with `as_of`: a day from `as_of` up to the highest accepted `day`. Anything else, or `known` without `as_of`, is `422`, checked after `as_of`" | highest day 20: `as_of=10&known=10`, `&known=20`; `&known=9`, `&known=21`, `known=10` alone, `&known=x`; `as_of=21&known=21` | 200, 200; 422 each |
| "as if the only requests made were those it accepted before it first accepted a request with a `day` greater than `known`" | highest day 12, then a scan of day 7 with 1.3.0 arrives | `as_of=8`: nothing; `as_of=8&known=11`: A1 with `opened_day` 4, version 1.0.0; `&known=12`: nothing, also after a day 13 comes |
| the same, two late scans | scan of day 7 (1.3.0) while the highest day is 12, scan of day 8 (1.1.0) while it is 13 | `as_of=9`: A1 from day 8; `&known=12`: nothing; `&known=11`: A1 from day 4 |
| the same, an exposure only a late scan opened | d1 ran 1.2.0; a scan of day 6 with 1.0.0 arrives on day 12 | `as_of=8`: A1 from day 6; `&known=11`: no A1; the summaries differ |
| the same, a flag with `since` (R4-e) | on day 30 A1 is flagged `since` 24 | `as_of=25`: exploited; `as_of=25&known=29`: not, `risk` a tenth; `&known=30`: exploited |
| R4-e, the other fields | an amendment to 95 and an acceptance on day 12; `as_of=8` with `known` 8, 11, 12 | the same record each time: `fix_by` 34, `accepted_until` null |
| "A team may fail to carry out an upgrade of a plan. The deployment then runs what it ran before" | a plan upgrades d1; no scan follows, or a scan reports the old version | the exposure stays open with its `opened_day`; the next plan offers the upgrade again |
| "`POST /_test/import` also accepts a document exported by the stage-3 service" | the fixture made by the stage-3 service, highest day 8 | 204; every read shows what stage 3 showed, with `accepted_until`, `amended_day`, `withdrawn_day` null |
| "A response completed before the export is repeated exactly as it was" | each of its ten keyed requests again, also after a restart | the same status and body, without the stage-4 fields |
| "the quarter continues from where the export left it" | a release of day 7; an amendment, an acceptance and a withdrawal from day 9 on | 409 `stale_time`; accepted, and `as_of=7` still shows what stage 3 showed |
| "a scan dated before the highest `day` the document records is `409 stale_time`" | scans of day 7 and day 8; with the highest day at 20, scans of day 7 and day 9 | 409, 200; 409, 200 |
| "`known` must also be at least that day; earlier is `422`" | `as_of=4&known=7`; `as_of=4&known=8` | 422; the same as `as_of=4` |

Choices the text leaves open are the "(Builder) S4 G3" lines in DECISIONS.md.

How it is built. An acceptance is kept as `[from, until, number]` per deployment and advisory
(`app/accepted.py`); every exposure record, the summary and both plan policies ask it for the day in hand.
`known` (`app/moments.py`, `app/known.py`): each time the highest accepted day rises, the day and the
request's number are kept. The cut of a day `known` is the number of the first request with a higher day.
After that request only two kinds of request can still say something about a day up to `known`: a late scan
and a flag with `since`; every other request carries a higher day and counts from its day on. So a day read
with `known` is the day as known now, minus the flags and late scans numbered at or after the cut. A
deployment with such a late scan is worked out again from the start of that scan's day, through the scans the
service had then and what each advisory said at each moment. Nothing is replayed and no day is stored twice.
An earlier service's document has no numbers: `state.base` is its highest day, the lowest day a scan may be
dated and the lowest `known` (`app/upgrade.py`). Tests: `tests/test_s4_acceptances.py` 12, `test_s4_known.py` 7,
`test_s4_import.py` 8.

Not covered by a test of mine: `known` with a late scan of a deployment whose packages come in through
requirements (`via` on that day), and "Upgrades that fail" beyond the Spec Tester's S4-36 (no code of its own:
what a deployment runs comes from its scans only).

## Stage 4 — improvement (Lead's go 74925430; clock 21 Dec 05:37 at the start, box ends 07:07)

The number: the plan loss of `world_4` quarters (profiles standard, shared, staggered, interrupted), measured
with the job's tool (`tools/loss.py --world 4`; my runs call its `play` on one quarter each, one service per
quarter, a fresh data folder, ports 18801 on). The starting version is `PLAN_POLICY=baseline` as it stands at
7c02c5f ("The policy of stage 3 applies, with every open exposure accepted on the plan's day left off the
list"); the default at the start of the step is `bundle`, the way stage 3 kept, with accepted exposures left
off.

### Where the loss comes from (seed 1, default size, one quarter of every profile, 05:39–05:42)

| profile | loss, baseline | loss, `bundle` | `bundle` / baseline |
|---|---|---|---|
| standard | 266019955 | 135711670 | 0.510 |
| shared | 359249288 | (below) | |
| staggered | 342080249 | (below) | |
| interrupted | 379239963 | 187584598 | 0.495 |

What became of the upgrades the plans offered (counted by wrapping the tool's own step that carries a plan
out; nothing of this is in the product):

| profile, policy | upgrades offered | carried out | already carried out, its scan still to come | the team failed it | the team carried out nothing that day |
|---|---|---|---|---|---|
| standard, baseline | 3261 | 78.0 % | 13.8 % | 8.2 % | 0 |
| shared, baseline | 3232 | 81.9 % | 7.9 % | 10.1 % | 0 |
| staggered, baseline | 3396 | 82.0 % | 8.2 % | 9.8 % | 0 |
| interrupted, baseline | 3379 | 69.2 % | 4.3 % | 8.7 % | 17.7 % |
| standard, `bundle` | 5672 | 79.3 % | 11.8 % | 8.9 % | 0 |
| interrupted, `bundle` | 6446 | 70.0 % | 3.4 % | 7.7 % | 19.0 % |

Other shares: the loss counted with the flags as the service was told them is 0.96–0.98 of the true loss, so
exploits found late cost 2–4 %; 99.6 % of the pairs that truly weigh were told to the service; 13–15 % of the
pairs held are accepted and weigh 0.

The situations, larger share first:
1. A slot spent on an upgrade that was already carried out, because its scan is late: 8–14 % of the offers,
   3–4 % on interrupted. The service sees the exposure still open and offers the same upgrade again.
2. A slot spent on a team that carries out nothing for days: 18–19 % of the offers on interrupted.
3. An upgrade the team failed: 8–10 % everywhere; one cannot know it before, only offer again after.
4. Exploits found late: 2–4 % of the loss.
5. Acceptances that end, amendments, withdrawals: small.

### The ways (each rests on a sentence of the stage text)

| way | kind | sentence | idea |
|---|---|---|---|
| `doubt` | counts what is likely to come | "A team may fail to carry out an upgrade of a plan. The deployment then runs what it ran before, and the scanner reports a change only when there is one (§8)." with "A scan's `day` may be up to 14 lower than the highest accepted `day`." | an upgrade offered before and not yet followed by a scan of its deployment either failed or waits for a late scan; it is weighed by the share of such earlier offers that turned out carried out, counted from the service's own plans and scans |
| `hold` | holds a choice back | the same two sentences | such an upgrade is not chosen at all while a scan dated the day after its offer may still come (15 days); the starting policy's finish still adds it when a slot would stay free |
| `crew` | weighs gain against what it uses up | "A team may fail to carry out an upgrade of a plan." | an upgrade is weighed by its team's share of offers carried out on the last days, the day before counting twice the day before that, from the service's records |
| `sure` | chooses together | both | `doubt` and `crew` together |

No figure comes from the tool: the shares are counted while the service runs (`app/trust.py`), the 15 days are
the 14 of "Late scans" and one for the day after the plan. All four finish the starting policy's way, so
rules 3 and 4 hold as under `bundle`.

The ways added after the first four, each on the same sentences unless another is named:

| way | kind | sentence | idea |
|---|---|---|---|
| `late` | counts what is likely to come, with chances | "Upgrades that fail" and "Late scans" as above | the chance an offered upgrade is still owed, from two shares of the records: how often a first offer was carried out, and how many of the carried ones had their scan come as late as this offer has waited |
| `both` | chooses together | the same | `late` and `crew` |
| `calm` | chooses together | the same | `hold` and `crew` |
| `spell` | looks further ahead | "A team may fail to carry out an upgrade of a plan." | a team's days with offers read in pairs: how the next day went after a day that looked like its last one; `wait` is `hold` with it, `chance` is `late` with it |
| `even`, `quick`, `fresh` | weigh gain against what it uses up | the same | `hold`, and a team weighed against the share of all teams, not against 1: a team at or above the usual share counts in full. The day before counts twice (`even`), four times (`quick`) the day before that, or alone (`fresh`) |
| `clear`, `sharp` | the same, held back when the records do not tell | the same | `even` and `quick` for those teams only whose share lies further below the usual one than chance alone gives (two standard deviations of a share counted from that many offers) |
| `mend`, `mind` | put to use what is left unused | "Accepted risk": "An accepted exposure stays in the list with its state" and rule 3, which does not ask an upgrade to close an exposure | after the plan of `hold` or `quick`, a slot that would stay free goes to an upgrade that closes an accepted exposure (`app/policy_waived.py`) |

### Measured (seed 1, default size, one quarter of every profile; loss and its share of baseline; the last column is the slowest answer in seconds, six runs at once)

| way | standard | shared | staggered | interrupted | all four | slowest |
|---|---|---|---|---|---|---|
| `baseline` | 266019955 (1.000) | 359249288 (1.000) | 342080249 (1.000) | 379239963 (1.000) | 1346589455 (1.0000) | 0.30 |
| `bundle` | 135711670 (0.510) | 160317518 (0.446) | 147968799 (0.433) | 187584598 (0.495) | 631582585 (0.4690) | 0.39 |
| `doubt` | 119122006 (0.448) | 149573106 (0.416) | 135436104 (0.396) | 186840847 (0.493) | 590972063 (0.4389) | 0.39 |
| `late` | 126318196 (0.475) | 155526158 (0.433) | 141860694 (0.415) | 188589599 (0.497) | 612294647 (0.4547) | 0.38 |
| `hold` | 120102990 (0.451) | 145489988 (0.405) | 132919191 (0.389) | 186360705 (0.491) | 584872874 (0.4343) | 0.38 |
| `crew` | 132746863 (0.499) | not run | not run | 177438436 (0.468) | - | 0.35 |
| `both` | 127641434 (0.480) | not run | not run | 177681088 (0.469) | - | 0.38 |
| `calm` | 122676490 (0.461) | 149716925 (0.417) | 135154191 (0.395) | 171792185 (0.453) | 579339791 (0.4302) | 0.34 |
| `spell` | not run | not run | not run | 189749009 (0.500) | - | 0.35 |
| `wait` | not run | not run | not run | 181999102 (0.480) | - | 0.36 |
| `even` | 119634816 (0.450) | not run | not run | 173005144 (0.456) | - | 0.35 |
| `clear` | 118414797 (0.445) | not run | not run | 173706257 (0.458) | - | 0.37 |
| `quick` | 120164957 (0.452) | 148077849 (0.412) | 134402512 (0.393) | 166068076 (0.438) | 568713394 (0.4223) | 0.34 |
| `fresh` | 118058198 (0.444) | not run | not run | 169661582 (0.447) | - | 0.38 |
| `mind` | 120301367 (0.452) | not run | not run | 166374617 (0.439) | - | 0.38 |
| `sharp` | 119783893 (0.450) | 147454366 (0.410) | 133241927 (0.390) | 175471538 (0.463) | 575951724 (0.4277) | 0.37 |

Every run finished, so the tool reported no broken rule in any of them (a broken rule stops the tool with an
error). `sure`, `chance`, `mend` were not measured: their parts did no better alone (`doubt` and `crew` are both
below `hold` and `calm`; `late` is below `doubt`; `mind`, the same addition on the better base, gained nothing:
the free slots are too few). `spell` and `wait` were run on interrupted only, the profile they aim at, and
did worse there than `crew`.

What the measurements say:
- Holding a standing offer back is the largest single gain (bundle 0.469 -> `hold` 0.434): the offers that
  were "already carried out, scan to come" fall from 11.8 % to 8.7 % on standard, 6.0 to 3.4 on shared, 5.4 to
  3.0 on staggered, 3.4 to 1.7 on interrupted.
- Weighing by the share of earlier second offers (`doubt`) or by a worked-out chance (`late`) does less than
  not choosing them at all: the finish offers them anyway when a slot is free.
- Weighing a team helps only where teams differ (interrupted: 0.491 -> 0.438 with `quick`); against 1 it
  costs on the other profiles (`calm` 0.461 on standard), against the usual share it does not.
- The two that measured best on seed 1: `quick` (0.4223) and `sharp` (0.4277).

### The two best on inputs not used before (seeds 4, 5, 6, default size, all four profiles; 06:05–06:25)

| way, seed | standard | shared | staggered | interrupted | all four | slowest (six runs at once) |
|---|---|---|---|---|---|---|
| `quick`, 4 | 55713941 | 76276612 | 67563517 | 91751865 | 291305935 | 0.35 |
| `sharp`, 4 | 55584570 | 74938811 | 67637699 | 90003367 | 288164447 | 0.34 |
| `quick`, 5 | 102354988 | 117557157 | 102059335 | 140263999 | 462235479 | 0.62 |
| `sharp`, 5 | 99836219 | 116816472 | 99904312 | 131281983 | 447838986 | 0.58 |
| `quick`, 6 | 68138299 | 74357919 | 68972696 | 85276444 | 296745358 | 0.40 |
| `sharp`, 6 | 68479181 | 72784100 | 69742380 | 86395493 | 297401154 | 0.34 |
| `quick`, 4–6 | 226207228 | 268191688 | 238595548 | 317292308 | **1050286772** | 0.62 |
| `sharp`, 4–6 | 223899970 | 264539383 | 237284391 | 307680843 | **1033404587** | 0.58 |

`sharp` has the lower total on the twelve unseen inputs (0.984 of `quick`; lower on 8 of the 12), so `sharp` is
kept and is `planner.DEFAULT`. On seed 1 `quick` was the lower one (0.4223 against 0.4277), by the interrupted
quarter alone; the number that counts is the one on inputs not seen before. `bundle`, the default of before the
step, on seed 6: standard 76553001 and interrupted 96285846, so `sharp` is 0.895 and 0.897 of it there (seed 1:
0.912 on all four). Baseline was not run on seeds 4–6.

The starting version is `PLAN_POLICY=baseline`, unchanged by this step; it can be rebuilt from 7c02c5f, where
the step began (the default there was `bundle`, still reachable as `PLAN_POLICY=bundle`).

Kept only because the tests hold (06:26–06:28, on 73c4386): `python -m unittest discover -s tests` in `stage-4/`
263 tests OK; `python tests/stage-4/local.py --src stage-4` 62 run, OK (1 skipped) with no settings and 62 OK
with `PLAN_POLICY=baseline`.

Left untried: exploits found late ("a flag with `since` makes past days exploited": an advisory weighed by the
share of earlier advisories of its kind that were flagged later, 2–4 % of the loss); amendments ("moves severity
and fix_by from its day on") beyond what the weight of the day already gives; an acceptance about to end weighed
ahead of its `until` (only free slots were tried, `mend`/`mind`); `sure`, `chance`, `mend` unmeasured; baseline
and `bundle` on all of seeds 4–6; the weights of `sharp` (the ten days, the four-to-one fading, the two standard
deviations) were not tuned one at a time.

### Answer times of the version handed in (`sharp`, no settings; 06:28–07:00, one run at a time, nothing else of mine running)

Measured with the job's tool (`tools/loss.py`'s `play` on `world_4`), which stops with an error when an answer
takes over 1 s or a rule is broken. Shared was the kind with the slowest answer at the default size, so the
largest size and the run with the clock at zero were played on shared.

| input | size | clock | loss | calls | slowest answer, s |
|---|---|---|---|---|---|
| standard, seed 2 | default | default | 108519312 | 11350 | 0.395 |
| shared, seed 2 | default | default | 130811425 | 11686 | 0.559 |
| staggered, seed 2 | default | default | 113926484 | 11637 | 0.352 |
| interrupted, seed 2 | default | default | 157032920 | 11298 | 0.394 |
| standard, seed 3 | default | default | 76021508 | 11414 | 0.304 |
| shared, seed 3 | default | default | 91993309 | 11911 | 0.314 |
| staggered, seed 3 | default | default | 86812601 | 11847 | 0.305 |
| interrupted, seed 3 | default | default | 115941054 | 11761 | 0.322 |
| shared, seed 2 | default | `PLAN_CLOCK_SHARE=0` | 320206005 | 12217 | 0.292 |
| shared, seed 2 | largest | default | stopped at day 155 by my own limit | 16573 | 0.461 |

- The slowest answer in these runs: 0.559 s; at the default size 0.559 s. A fifth of the second stays spare in
  every run (the mark is 0.8 s). No run reported a broken rule.
- With the clock at zero the tool reports no broken rule: an answer cut short is the starting policy's plan
  and keeps rules 3 and 4. Its loss on that input, 320206005, is 2.45 times that of the default with its
  clock (130811425); baseline itself was not run on that input.
- The largest quarter did not finish inside the five minutes a command of mine may run: my own limit stopped
  the service at day 155 after 16573 calls (the tool then reports "no response within 1 s" for the call that met
  the stopped service; that is my limit, not a late answer). Up to that day no answer took more than 0.461 s.
  The days after it were not measured.
- Six runs at once (the measuring batches above, all under load): the slowest answer of `sharp` was 0.58 s.
- The clock setting stays at the default `PLAN_CLOCK_SHARE=0.25`.
