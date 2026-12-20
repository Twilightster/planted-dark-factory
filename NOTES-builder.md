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
