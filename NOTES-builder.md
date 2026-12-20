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
