# Stage 4 prep (Reviewer): audit list, 8 planted bugs, loss.py on world_4

**Asked:** Lead 1c47d215 / 5e4f7228. **Sources read:** `challenges/exposure/spec/stage-4.md` (115 lines), PLAN.md stage 4 done-when 1–13 (68c1ac9), `world_4.py`. No product code was opened; the bugs below are written as rules and intended edits, and the anchors are found at plant time.

## loss.py on world_4 (this commit)
- `--world 4` is added; `--profile` takes `world_4.PROFILES` = standard, shared, staggered, interrupted (default standard); `--past all` and `--size largest` work as on world 3 (`world_4.largest` is world_3's: interrupted takes the shared sizes, 85 packages / 595 advisories). The end audit is `world_4.audit`, which also reads the days kept as known.
- Checked without a service (raw: `stage-4-raw/prep/loss-world4-check.txt`): a bad profile is refused with the four names; `--profile` on world 2 is refused; `--world 4 --profile interrupted --seeds 7` on an empty port builds the quarter and reports BROKE ConnectError for seed 7. Seed 7 quarters: 74 amendments and 11 withdrawals on every profile, 30 blocked team-days on interrupted.
- Real runs wait for a stage-4 service.

## Audit list (each check names its sentence in spec/stage-4.md, with its PLAN line)
| # | Sentence (stage-4.md) | PLAN | Check |
|---|---|---|---|
| D1 | amendments "with `day` and at least one of `ranges` and `severity`" | 2 | neither → 422; each alone → 200 `{"advisory"}` with new values; bad ranges/severity as §7 → 422 |
| D2 | withdrawal "with `day` only" … "exposes nothing" | 2 | extra field → 422; after it no open exposure, summary drops it |
| D3 | "Both take an `Idempotency-Key` as in §12" | 2 | same key+body → same response, applied once; same key other body → §12 answer |
| D4 | "Amending, withdrawing or flagging (§7) a withdrawn advisory is `409 withdrawn`" | 2 | all three, and check order against 404/422 |
| D5 | record "always carries `amended_day` … and `withdrawn_day`" | 2 | null before, set after; current ranges/severity |
| D6 | "`since` … an integer from 0 to the flag's `day`. Anything else is 422" | 3 | -1, day+1, 1.0, true, "3" → 422; 0 and day → ok |
| D7 | "`since` earlier than `published_day` is `409 before_publication`" | 3 | published_day-1 → 409, published_day → ok; order vs 422 |
| D8 | "`exploited_day` becomes `since`; without it, the flag's `day`" | 3 | both forms; fix_by/overdue follow |
| D9 | requests "ordered by `day`, same `day` by acceptance order" | 4 | late scan inserted between same-day requests |
| D10 | an advisory has "the ranges and severity of its last amendment up to then", nothing before publication or after withdrawal | 4 | as_of before / after amendment day; after withdrawal |
| D11 | exposure runs "from the moment rule 2 starts to hold until it stops", `opened_day` = first moment | 4 | late scan opening an exposure in the past sets opened_day to the scan's day |
| D12 | "`fix_by` … for the advisory's `severity` on the day read" | 5 | amendment raising severity changes fix_by now and not as_of before it |
| D13 | "Reading the past" shows each day as known now, incl. a late scan | 5 | as_of read before and after a late scan for that day |
| D14 | "up to 14 lower … Any lower is `409 stale_time`" | 6 | high-14 ok, high-15 → 409; non-scan with lower day → §3 rule |
| D15 | lower-day scan "changes what that deployment runs only until the later scan" | 6 | runs after the later scan unchanged; `last_scan_day` = highest |
| D16 | `known` "a day from `as_of` up to the highest accepted `day`… checked after `as_of`" | 7 | known<as_of, >high, missing as_of, bad as_of+bad known → as_of's error |
| D17 | "as if the only requests made were those it accepted before it first accepted a request with a `day` greater than `known`" | 7 | a late scan accepted after day known+1 is left out |
| D18 | acceptance → 201 with `from` = `day`; "`until` … at least `day`" | 8 | until=day ok, day-1 → 422 |
| D19 | unknown / other team's deployment 404; no open exposure (incl. unknown advisory) `409 not_exposed`; idempotent §12 | 8 | each, plus check order |
| D20 | accepted "`from` at most that day and `until` at least that day"; `accepted_until` highest; not overdue, weight 0; rule 4 does not count | 8 | days from-1, from, until, until+1; two acceptances overlap |
| D21 | failed upgrades: "nothing in the service assumes a plan was carried out" | 9 | plan, no scan, next plan repeats it; interrupted profile via loss.py |
| D22 | stage-3 import: "a response completed before the export is repeated exactly"; then scan before doc day → stale_time; `known` below → 422 | 10 | import a stage-3 export, replay key, both refusals |
| D23 | starting policy leaves accepted exposures off the list, PLAN_POLICY=baseline | 11 | plan with an accepted exposure under baseline |
| D24 | stage 1–3 rules hold (restart, idempotency, check order, 50 in flight within 1 s, dashboard) | 12 | earlier tests unchanged; DECISIONS lines |
| D25 | improved policy lower than starting, breaks no rule | 13 | loss.py --world 4, every profile, both policies |

**Seat checks every stage:** (a) a body declared over the limit is refused within seconds when the rest never arrives; (b) after a hard kill every record kind is back: amendments, withdrawals, `since` flags, late scans (and the run they rewrite), acceptances, the known-cut, and the Idempotency-Key records of amendments, withdrawals and acceptances.

**Own probes (≤5):** P1 an acceptance and a withdrawal of the same advisory racing; P2 an amendment, then a late scan dated before the amendment, then `as_of` between them; P3 the same Idempotency-Key on an amendment and a withdrawal at once; P4 a hard kill between a late scan and the next scan of that deployment; P5 accept, then a later scan closes the exposure, then the same acceptance again (idempotent replay vs not_exposed).

## Planted bugs (8, each breaks one rule; data lost or corrupted)
| PB | Kind | Rule (sentence) | Intended edit |
|---|---|---|---|
| PB1 | boundary | D14 "up to 14 lower … Any lower is `409 stale_time`" | late-scan limit 14 → 15, so a scan 15 days lower is stored |
| PB2 | ordering | D15 "changes what that deployment runs only until the later scan" | a late scan replaces the deployment's current packages (and `last_scan_day`) instead of only the days before the later scan |
| PB3 | time/dates | D10 "the ranges and severity of its last amendment up to then" | an amendment is applied from publication, so reads of days before the amendment show the new values |
| PB4 | time/dates | D17 "a request with a `day` greater than `known`" | the cut uses `>=`, so requests of day `known` itself are left out |
| PB5 | restart | seat check (b), PLAN 12 | log replay skips acceptances, so after a hard kill they are gone (and a repeated key creates anew) |
| PB6 | parallel | D3/D19 "idempotent as in §12" | the Idempotency-Key lookup is split from the store (a yield between), so two parallel calls with one key and different bodies both apply |
| PB7 | rejected input | D6 "an integer from 0 to the flag's `day`" | a boolean `since` is accepted (true → 1), corrupting `exploited_day` |
| PB8 | boundary/import | D22 "a scan dated before the document's highest `day` is `409 stale_time`" | after a stage-3 import the scan floor is high-14 instead of the doc day, so a late scan rewrites the imported past |

Reserves if an anchor cannot be found: R1 acceptance `until` taken as exclusive (D20); R2 withdrawal not replayed on restart (seat check b).

Each bug: planted alone in a frozen clone, service from source; tests/stage-4 and the harness stage 4 run against it; caught or not decided by the runs; restored with `git checkout -- stage-4`; commit after every second bug.
