# Exposure — stage 1

Backend that tracks what each deployment runs, which advisories it is exposed to, and
which upgrades to make each day. HTTP API only; Python standard library, no dependencies.

## Layout

| File | Job |
|---|---|
| `app/__main__.py` | start: reads `PORT`, `HOST`, `DATA_DIR` |
| `app/httpd.py` | HTTP: reads a request (size limit from the declared length), writes the answer |
| `app/routes.py` | route table: path, handler, who may call |
| `app/service.py` | the request pipeline in the order of spec §4, one lock |
| `app/validate.py` | input validation (422) |
| `app/errors.py` | the error type and shape |
| `app/state.py` | in-memory records; changes only through ops |
| `app/store.py` | durable storage: snapshot + synced journal |
| `app/handlers/` | one file per group of endpoints |
| `app/versions.py` | versions, ranges and package names (§3) |
| `app/exposures.py` | open, close, fix-by, weight, summary (§9, §11) |
| `app/planner.py` | the plan policies by name; unset `PLAN_POLICY` runs the kept one, `PLAN_POLICY=baseline` the §14 starting policy |
| `app/policy_common.py` | what the improved policies share: pairs, versions worth looking at, the planning clock |
| `app/policy_gain.py`, `policy_ahead.py`, `policy_odds.py`, `policy_spare.py`, `policy_fade.py` | one measured way each (see `NOTES-builder.md`) |
| `app/policy_trace.py`, `policy_boot.py` | a diagnostic line per plan (`PLAN_TRACE`), not used in normal running |
| `app/transfer.py` | export and import with a checksum (§13) |
| `tests/` | unit tests |

## Plans

`POST /plans` keeps rules 3 and 4 of §1 with every policy. Started with no settings the service
plans with `ahead`: one upgrade per deployment and package, scored by all the weight it closes
minus what it opens over the days ahead (the x5 after fix_by on the days it applies; the span
is longer for a deployment whose next window is far off or falls on a day with few slots), and
to the newest version among those that leave the same advisories. `PLAN_POLICY=baseline` is the policy
of §14 as written. A plan works against a clock: the scoring stops once half of the one second
an answer may take has passed since the call came in (`PLAN_CLOCK_SHARE`, default 0.5) and the
rest is filled the quick way, so such an answer still keeps every rule but can differ from one
run to the next.

## Durability

Every accepted request is one journal line, written and synced before its response is
sent. At start the snapshot is read and the journal replayed, so a kill at any moment
loses nothing that was answered. See `RUN.md` for commands.
