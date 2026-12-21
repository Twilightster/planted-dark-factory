# Exposure — stage 4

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
| `app/versions.py` | ecosystems, the package key (ecosystem plus name), versions and ranges as input (§3, stage 2) |
| `app/orders.py` | the version texts and orders of `plain`, `wren`, `heron` and `crane` |
| `app/exposures.py` | open, close, fix-by, weight, summary (§9, §11) |
| `app/slots.py` | counting a plan's slots: one per `plain` upgrade, one per package and version otherwise |
| `app/handlers/freezes.py` | `POST /freezes` |
| `app/planner.py` | the plan policies by name; unset `PLAN_POLICY` runs the kept one, `PLAN_POLICY=baseline` the §14 starting policy |
| `app/policy_common.py` | what the improved policies share: pairs, versions worth looking at, the planning clock |
| `app/policy_gain.py`, `policy_ahead.py`, `policy_odds.py`, `policy_spare.py`, `policy_fade.py` | one measured way each (see `NOTES-builder.md`) |
| `app/requires.py` | stage 3: the `requires` of a release as input and as kept, requires and holds, top-level packages and `via` |
| `app/rule3.py` | stage 3: rule 3's requirements for a plan in the making, and the fewest upgrades of one deployment that close an exposure together (rule 4) |
| `app/policy_start.py` | stage 3: the starting policy (walks, then sets) and `settle`, which makes every other way keep rules 3 and 4 |
| `app/policy_group.py`, `policy_ride.py`, `policy_guard.py` | the stage 2 ways: upgrades that share a slot chosen together, free rides on slots taken (the kept policy of stage 2), exposures kept from opening |
| `app/policy_bundle.py` | stage 3: the ways `fit` and `bundle` (the kept policy of stage 3): a set of one deployment's upgrades weighed as one choice |
| `app/trust.py` | stage 4: the ways that weigh an upgrade by what the service's own plans and scans say it is likely to do (`sharp` is the kept policy) |
| `app/policy_waived.py` | stage 4: the ways `mend` and `mind`: a slot left free goes to an upgrade that closes an accepted exposure |
| `app/load.py` | the calls waiting behind the one in hand, counted for the planning clock |
| `app/policy_trace.py`, `policy_boot.py` | a diagnostic line per plan (`PLAN_TRACE`), not used in normal running |
| `app/transfer.py` | export and import with a checksum (§13); reads a stage-1, a stage-2 and a stage-3 export as well |
| `app/upgrade.py` | stage 2, 3 and 4 "Upgrades": a state document of an earlier service brought to this one's form |
| `app/past.py` | stage 3: `as_of`, the fleet as it stood at the end of an earlier day |
| `app/handlers/amend.py` | stage 4: `POST /advisories/{id}/amendments` and `/withdrawal` |
| `app/advisory_log.py` | stage 4: what an advisory said at each moment (publication, amendments, withdrawal) |
| `app/late.py` | stage 4: a scan dated before the highest accepted day, put in its place among the deployment's scans |
| `app/handlers/acceptances.py` | stage 4: `POST /acceptances` |
| `app/accepted.py` | stage 4: the acceptances of a deployment and advisory, and whether a day is covered |
| `app/moments.py` | stage 4: the order of acceptance: when the highest day rose, which scans came late, when a flag came |
| `app/known.py` | stage 4: `known`, a day as the service knew it at the end of a later day |
| `app/dashboard/` | `GET /dashboard`: `page.html` (markup), `page.css` (design system and layout), `page.js` (behaviour), put into one document |
| `tests/` | unit tests |

## Ecosystems and versions (stage 2)

A package is its ecosystem and its name together; a request without `ecosystem` means `plain`.
Inside the service the pair is one key, `<ecosystem>/<name>`; every record shows `ecosystem`
beside `package`. `app/orders.py` turns a version text into a key that compares as its
ecosystem's order says; two texts with equal keys are the same version, so `2.0` and `2.0.0`
of a `heron` package are one release. Records keep the text as the request wrote it: a release
as released, ranges as published, a deployment's packages and an exposure's version as the
latest scan wrote them, an upgrade as the release was released.

## Slots, yanks and freezes (stage 2)

A plan's size is counted in slots (`app/slots.py`): every upgrade of a `plain` package takes one,
and all upgrades of one `wren`, `heron` or `crane` package to the same version take one together.
`POST /yanks` (feed) marks a release that plans no longer move to; it stays released, so it cannot
be released again and a scan may still report it. `POST /freezes` (the deployment's team, or ops)
keeps a deployment out of every plan from `from` to `until`, both days included. Yanks and freezes
are journal entries like every other change and are read back at start.

## Dashboard and upgrades (stage 2)

`GET /dashboard` needs no token and serves one HTML document with its style and script inside it,
so the browser loads nothing else. The page asks for the ops token, reads `GET /summary` and then
`GET /exposures?limit=50` (with `&ecosystem=` only when an ecosystem is chosen) and shows the five
figures and the first 50 open exposures. Any other token shows a message and nothing of the fleet.
Refresh reads again with the token the fleet was opened with and the chosen ecosystem. The
elements the text names carry its `data-testid`s and hold the exact value only; a reading such as
"9 days late" sits beside them.

`POST /_test/import` also takes an export of the stage-1 service (`exposure-export/1`): every
package becomes a `plain` one, the day, the plans and the kept answers stay, so a stage-1 answer
is repeated as stage 1 gave it.

From stage 4 an exposure whose risk is accepted on the day shown reads "accepted to day N" beside its
fix-by day instead of the days left or late. On a narrow screen a row is two lines: deployment, advisory
and state, then package, version and the fix-by day.

## Amendments, withdrawals and exploits found late (stage 4, group 1)

`POST /advisories/{advisory_id}/amendments` (feed) gives an advisory new `ranges`, a new `severity`
or both from its `day` on; `POST /advisories/{advisory_id}/withdrawal` (feed) takes it back, and
from that day it exposes nothing. Both take an `Idempotency-Key`. A withdrawn advisory is
`409 withdrawn` to an amendment, a withdrawal and a flag. Every advisory record carries
`amended_day` and `withdrawn_day`. A flag may carry `since`, the day from which the advisory has
been exploited (0 to the flag's `day`, not before its `published_day`): it becomes the
`exploited_day`. The two calls are in `app/handlers/amend.py`; the state changes are the ops
`amendment` and `withdrawal` in `app/state.py`, and `app/exposures.py` settles the exposures
of the advisory from that day (`after_amendment`).

## Moments and late scans (stage 4, group 2)

Requests are ordered by `day` and, within a day, by the order of acceptance: the state counts
accepted changes and keeps that number with every scan and with every entry of an advisory's
history. A scan may be dated up to 14 days below the highest accepted `day` (lower is
`409 stale_time`; every other request keeps the rule of §3). It changes what the deployment
runs only until the deployment's next scan, `last_scan_day` stays the highest day, and the answer
shows the deployment as it is now. The deployment's exposures are worked out again from the
late scan's moment, against what each advisory said at each moment, so `?as_of=` shows every day
as it is known now. An exposure's `fix_by`, and its weight in a summary, follow the advisory's
severity on the day read.

## Accepted risk, what was known, and a stage-3 export (stage 4, group 3)

- `POST /acceptances` (a team for its own deployments, ops) accepts the risk of one open exposure from the
  request's `day` to `until`. Every exposure record carries `accepted_until`. On a day it is accepted an
  exposure is not `overdue`, adds nothing to `risk`, and no plan counts it (both policies).
- `GET /exposures` and `GET /summary` take `known` together with `as_of`: the day `as_of` as the service knew
  it at the end of day `known`. Late scans and flags with `since` that arrived after the first request of a
  higher day are left out; nothing else can change an earlier day.
- `POST /_test/import` takes a stage-3 export (`exposure-export/3`); this service's own export is
  `exposure-export/4`. After the import of an earlier service's document a scan dated before the document's
  highest day is `409 stale_time` and `known` starts at that day: the document does not say in which order
  its requests came.
- An upgrade a team did not carry out needs nothing: what a deployment runs comes from its scans only.

## Reading the past and upgrades (stage 3)

`GET /exposures`, `GET /summary` and `GET /deployments/{deployment_id}` take `as_of`, a day from 0
to the highest accepted day, and answer for the end of that day: the exposures open then with the
version and `via` of the scan of then, `exploited` and `overdue` as on that day, the summary with
that day's criticality, the deployment with its criticality, windows and latest scan of then.
Anything else in `as_of` is `422 validation_failed`, checked after `limit` and `after`. The
highest accepted day itself is the present.

Nothing is kept twice for this: each deployment keeps its scans with what each one changed, its
changes of criticality and windows with their day, and every exposure keeps the day it opened and
the day it closed. These are part of the state, so the past is there after a restart and travels
in an export.

`POST /_test/import` also takes an export of the stage-2 service (`exposure-export/2`): no release
requires anything, every package keeps its ecosystem, the day, plans, yanks, freezes and kept
answers stay. An older document (stage 1 or 2) holds no past: after such an import `as_of` below
the document's day is `422 validation_failed`. This service's own export is `exposure-export/3`.

## Plans

`POST /plans` keeps rules 3 and 4 of §1 with every policy. Started with no settings the service
plans with `sharp`, which is `bundle` as described here with one more weight (next paragraph but one). An upgrade is scored by all the weight it closes minus what it opens over
the days ahead (the x5 after fix_by on the days it applies; the span is longer for a deployment
whose next window is far off or falls on a day with few slots). For a package no requirement
touches the choice is that of the stage 2 way `ride`: the newest version among those that leave
the same advisories, and a slot goes to whichever removes most, one `plain` upgrade or one
version of a `wren`, `heron` or `crane` package for every deployment that gains from it. For a
package a requirement ties to another, the version weighed is one rule 3 allows for that
deployment. An exposure that no single allowed version closes is weighed as the set of its
deployment's upgrades that closes it (rule 4's "set of upgrades of one deployment"), the whole
set as one choice: what all its upgrades remove against the slots they take. Sets and single
choices stand in one order, the most removed per slot first; the sets are looked for first,
the heaviest exposure first, for as long as the clock allows. When every slot is taken, other
deployments ride on the slots taken where rule 3 allows it. The plan is then finished the
starting policy's way, so a slot stays free only when rule 4 lets it. On a day whose slots are
not scarce (the way `ride`, finished that way, still leaves a slot free) that plan is the answer.

Stage 4 (`sharp`, the kept policy): a team may fail an upgrade, and a scan may come up to 14 days late, so an
upgrade of an earlier plan that no scan of its deployment has followed either failed or was carried out with
its scan still to come. Such an upgrade is held back: it is not chosen while a scan dated the day after its
offer may still come (15 days), unless a slot would stay free, where the starting policy's finish adds it as
rule 4 asks. Every other upgrade is weighed by its team: the share of the team's offers of the last ten days
that a scan showed carried out, the day before counting four times the day before that, against that share
for all teams; a team at or above the usual share counts in full. A team is weighed only when its share lies further below the usual one than chance alone gives (two standard deviations of a share counted from that many offers); `quick` is the same without that test.
All of it is counted from the plans the service gave and the scans it accepted, while it runs; with no
records yet every upgrade counts in full and the plan is that of `bundle`. An accepted exposure is left off
the list by every policy until its acceptance ends.

`PLAN_POLICY=baseline` is the starting policy of the text as written; `PLAN_POLICY=bundle` is the
default of before the stage 4 improvement step, `ride` that of before stage 3's, `fit` is `bundle` without the sets. A plan
works against a clock: looking for sets stops once a quarter of the one second an answer may
take has passed since the call came in (`PLAN_CLOCK_SHARE`, default 0.25); the time the calls
waiting behind the plan are expected to take, from the service's own running mean of a read's
time, counts against it. So does the part of a plan the clock cannot cut (its tables before, the
starting policy's finish after), as timed in the last five plans: the answer aims at half the
answer time (`PLAN_ANSWER_SHARE`), so a slow machine gets less improving work. What is left is
filled the quick way, and with no time left at all the plan is the starting policy's. Such an answer keeps every rule but can differ from one run to
the next.

## Durability

Every accepted request is one journal line, written and synced before its response is
sent. At start the snapshot is read and the journal replayed, so a kill at any moment
loses nothing that was answered. See `RUN.md` for commands.
