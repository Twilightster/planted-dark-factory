# Stage 1: planted bugs for the high-risk rules S1-24, S1-47, S1-59 (and PB6, S1-56)

By the Spec Tester, for the Lead. Base: `stage-1` at c22343c, one scratch copy per bug
outside the repo (`../st-work/pb-s24`, `pb-s47`, `pb-s59`, `pb-6`); the repo's product code
is untouched. Each copy was started by the tests' own runner and by the driver, with
`python -m app`, a free port and a fresh data folder.

    python tests/stage-1/local.py --src <copy>/stage-1
    python tools/drive_s1.py --src <copy>/stage-1 --policy baseline --seed 600 --sequences 8

| bug | rule | tests/stage-1 (176) | driver, seeds 600-607 | caught |
|---|---|---|---|---|
| HR-1 | S1-24 check order | 33 failures in 6 tests | 4 of 8 sequences differ | yes, both |
| HR-2 | S1-47 close and reopen | 4 tests fail | 2 of 8 sequences differ | yes, both |
| HR-3 | S1-59 weight and summary | 2 tests fail | 1 of 8 sequences differs | yes, both |
| PB6 (Reviewer) | S1-56 one plan a day | was 0; now the new test fails, 3 runs of 3 | 0 | yes, by the new test |

No new test was needed for HR-1 to HR-3. PB6 needed one; it is in this commit.

Two errors in these runs are not from the bugs: three suites ran side by side and the
machine ran out of client ports (`WinError 10048` in one test of the HR-1 run), and one
restart test of the HR-3 run reached its own socket while the service was not listening yet
(`BadStatusLine`). The restart test's wait is hardened in this commit.

## HR-1, S1-24: the body is checked before what the caller may do

```diff
--- stage-1/app/service.py
+++ pb-s24/stage-1/app/service.py
@@ -40,6 +40,8 @@
                 caller = self.state.caller_of(req.token)
                 if caller is None:
                     raise ApiError(401, "unauthenticated", "missing or unknown token")
+                if route.kind != "read":
+                    route.module.parse(validate.parse_json(req.raw))   # PLANTED: body before permission
                 if caller.split(":", 1)[0] not in route.roles:
                     raise ApiError(403, "forbidden", "this caller may not make this call")
                 mod = route.module
```

Failing tests (422 where 403 or 404 is due):

- `test_01_reset_auth_tokens.Callers.test_known_token_without_the_right_is_403`, 21 cases
  (every write route with a token of another role)
- `test_01_reset_auth_tokens.Callers.test_permission_is_checked_before_the_path_id`
- `test_03_deployments.Changes.test_an_unknown_deployment_is_404`
- `test_03_deployments.Scans.test_an_unknown_deployment_is_404`
- `test_06_order_keys_parallel.CheckOrder.test_path_id_before_body_and_key`
- `test_06_order_keys_parallel.CheckOrder.test_permission_before_path_body_and_key`, 8 cases

Driver: seeds 601, 604, 606, 607. Shortest sequence, seed 604, two calls: reset, then
`POST /deployments/d6/changes {"day": 0}` with a team token; model 403 forbidden, service
422 validation_failed.

## HR-2, S1-47: a reopened exposure keeps its old opened_day and fix_by

```diff
--- stage-1/app/exposures.py
+++ pb-s47/stage-1/app/exposures.py
@@ -29,7 +29,8 @@
     mine = state.open.setdefault(dep_id, {})
     now = holds(state, dep, adv)
     if now and adv_id not in mine:
-        mine[adv_id] = [day, fix_by(day, adv["severity"])]
+        old = [c for c in state.closed if c[0] == dep_id and c[1] == adv_id]   # PLANTED
+        mine[adv_id] = [old[-1][2], old[-1][3]] if old else [day, fix_by(day, adv["severity"])]
     elif not now and adv_id in mine:
         opened, due = mine.pop(adv_id)
         state.closed.append([dep_id, adv_id, opened, due, day])
```

Failing tests:

- `test_04_exposures.Opening.test_closed_and_open_again_is_a_new_exposure`
- `test_04_exposures.Opening.test_several_ranges`
- `test_07_restart_transfer.Restart.test_every_record_survives_a_hard_kill`
- `test_07_restart_transfer.Transfer.test_an_import_restores_the_exporting_service`

Driver: seeds 602 (`POST /plans` lists another upgrade than the §14 plan) and 607
(`GET /summary` differs).

## HR-3, S1-59: the exploited x10 applies when exploited_day < d instead of <= d

```diff
--- stage-1/app/exposures.py
+++ pb-s59/stage-1/app/exposures.py
@@ -57,7 +57,7 @@
     w = crit * adv["severity"]
-    if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
+    if adv["exploited_day"] is not None and adv["exploited_day"] < day:   # PLANTED
         w *= 10
@@ -86,7 +86,7 @@
                 exploited += 1
-                if adv["exploited_day"] <= day:
+                if adv["exploited_day"] < day:   # PLANTED
                     w *= 10
--- stage-1/app/planner.py
+++ pb-s59/stage-1/app/planner.py
@@ -51,7 +51,7 @@
             w = crit * adv["severity"]  # the weight on the plan's day (§11)
-            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
+            if adv["exploited_day"] is not None and adv["exploited_day"] < day:   # PLANTED
                 w *= 10
```

Failing tests:

- `test_05_plans_summary.Summary.test_weight_steps`
- `test_05_plans_summary.Summary.test_overdue_without_exploited`

Driver: seed 605, six calls: an advisory flagged exploited on day 93, then `GET /summary`;
model risk 39,000, service 7,500.

No plan test failed: the tests that pin a plan flag the advisory on an earlier day than the
plan's day. The driver's plans are compared with the §14 plan and a flag on the plan's own
day comes up there, but not in these eight seeds.

## PB6 (from the Reviewer), S1-56: POST /plans runs without the service lock

```diff
--- stage-1/app/service.py
+++ pb-6/stage-1/app/service.py
-            with self.lock:
+            with (contextlib.nullcontext() if req.path == "/plans" else self.lock):  # PB6
```

A client can observe it, at the full volume of §2, where working out a plan takes a few
tenths of a second. `python tools/time_plans_s1.py --src <copy>/stage-1 --rounds 4` (six
plans for one day among 50 requests in flight) got two 201 for one day in 2 of 4 rounds. The
old volume test `test_3_fifty_in_flight_each_within_1_s` sends those six plans once, so it
catches the bug only some of the time (1 of 3 runs here).

New test: `test_08_volume.Volume.test_4b_twenty_plans_a_day_at_once_give_one_plan`. On the
full volume, for each of days 3 to 8, twenty `POST /plans {"day": d, "slots": 1000}` at once:
exactly one 201 with 1,000 upgrades, nineteen 409 already_planned; afterwards a further plan
for day 8 is 409 already_planned and the summary is unchanged but for the day.

| build | `--pattern "test_08*.py"` |
|---|---|
| PB6 copy, run 1 | new test fails: three 201 for one day |
| PB6 copy, run 2 | new test fails |
| PB6 copy, run 3 | new test and test_3 fail |
| c22343c | 6 of 6 pass |
| 7b57831 | 6 of 6 pass |
