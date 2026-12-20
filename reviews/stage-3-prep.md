# Reviewer prep: stage 3 (from spec/stage-3.md, PLAN.md "Stage 3" and test/world_3.py only; no product code opened)

## Gate
**Harness:** I run it from the kickoff folder.

`.venv\Scripts\python.exe -m harness run --track exposure --repo <fresh clone> --stage 3 --out checks-c10\<new>`

- The stage 1, 2 and 3 lines must each read pass, and the claimed stage must be 3. I quote them word for word.
- If an earlier stage fails, the gate fails, whatever the summary line says.

**Container:** built once from `stage-3/` per its RUN.md, with `docker build --network none`, and run with `--network none`.
- Inside it: tests/stage-3, then tests/stage-2 and tests/stage-1 unchanged from their own folders.
- `docker kill` and then `docker start`. Every record must still be there afterwards, and so must the past: an `as_of` read must give the same answer before and after.

**Other runs on the clone:**
- Team suite under PLAN_POLICY unset, then under PLAN_POLICY=baseline.
- `tools/s1_on_later.py`, plus the same for tests/stage-2 against stage-3.
- Each failure that the stage-3 text causes must match a DECISIONS line quoting its sentence.

## Loss tool: `tools/loss.py --world 3 --profile <p>`
- I added `--world 3`, `--profile standard|shared|staggered` (world_3.PROFILES) and `--past all`.
- `--size largest` uses `world_3.largest(profile)`:
  - standard: 300 deployments, 20 teams, 100 packages, 600 advisories, 180 days;
  - shared and staggered: 85 packages and 595 advisories, since each bundle wave adds 3 packages and 1 advisory.
- The audit is `world_3.audit`: stage 2's audit, then `past()` on day 0, every seventh day and the day before the last. `--past all` reads every day.
- Worlds 1 and 2 are unchanged. Raw output is in `stage-3-raw/prep/`:
  - world 2 seed 1 on the stage-2 clone at e0fe2b4 under the default gives **35,981,825**, the same as `stage-2-measure.md`;
  - world 3, shared seed 1 and staggered seed 2, against stage-2: BROKE on day 0, because stage-2 answers 422 "unknown field: requires". So the tool reaches the service, and stage 2 is no stand-in;
  - `--profile` with `--world 2` is refused.

**Measurement plan (done-when 10):**
- Policies: PLAN_POLICY=baseline against the default.
- Each profile, at default size: seeds 1–3 plus 2 of my own.
- Each profile, at largest size: 1 seed of my own.
- Improved must be lower in total and break 0 quarters.

**Answer time:** the same runs, one at a time, give the slowest answer.
- Stage 2's 50-in-flight timing is repeated with `as_of` reads at full volume, against a limit of 1 s.
- The fault line is 4/5 of the limit, 0.8 s.

## Always checked
- A body declared over the size limit is refused within seconds, even when nothing more arrives. This now includes a release with 10 requires.
- Every record kind survives a hard kill: releases with requires, the end-of-day past for every day (as_of reads compared before and after), key records, and the state after a stage-2 import.

## Audit list (check | sentence of stage-3.md it tests)

| # | Check | Sentence |
|---|---|---|
| C1 | `requires` with 0, 1 and 10 entries gives 201. 11 entries, a non-list, an entry missing `package` or `range`, an unknown field inside an entry, and a range not as §3 (introduced ≥ fixed, both null, bad grammar) each give 422 | "a list of up to 10 requirements, each naming another package … and a range of its versions" |
| C2 | Range bounds are judged in the release's ecosystem order: a heron `2.0`/`2.0.0` pair is introduced = fixed and gives 422, and a wren-only text in a crane release gives 422 | "Ranges are as in §3, in the ecosystem's order" |
| C3 | Requiring its own package gives 422. The same package twice in one release gives 422 | "names a package other than the release's own, at most once per release" |
| C4 | Requiring a package with no release yet gives 201 | "The package it names need not have a release yet." |
| C5 | The release record and key replays show `requires: []` when there is none, and the list exactly as given, with ranges kept as written | "The release record always shows `requires`, `[]` when there is none." |
| C6 | `requires` naming another ecosystem's package is impossible by form, since an entry has no `ecosystem`. An entry carrying `ecosystem` is an unknown field → 422 (conservative reading, unless DECISIONS rules otherwise) | "each naming another package of the same ecosystem" |
| C7 | "requires" follows the running version's release. After a scan moves `api` from 2.0.0 to 1.0.0, `api`'s requirements are 1.0.0's. A running version with no release requires nothing | "A package requires another … when the release of the version the deployment runs lists it." |
| C8 | Top-level: if `api → libz`, then libz is not top-level and api is. A requirement on a package the deployment does not run makes nothing non-top-level | "top-level when no other package the deployment runs requires it" |
| C9 | `via`, in package order with no repeats: a diamond (api → mid → libz, worker → libz) gives `["api","worker"]`. A top-level vulnerable package gives itself. A cycle (a → b → a, with the vulnerable package inside it) gives `[]`. Package order across names such as `a10`/`a9` and upper case is string order | "the top-level packages from which the exposure's package can be reached … in package order, without repeats; the list is empty when no top-level package reaches it" |
| C10 | `via` follows requirements whether or not they hold, and changes when a scan or a release changes a requirement. It is on every exposure, listing and filtered | "Every exposure gains `via`" |
| C11 | Rule 3, third sentence: no plan leaves a requirement of an upgraded package broken, nor a requirement on one. The text's example: libz 2.0.0 is never chosen while worker 2.0.0 runs | Rule 3 "… every requirement of an upgraded package holds, and so does every requirement on an upgraded package" |
| C12 | Upgrades are carried out together: api, worker and libz move in one plan on one day, and the check is made on the state after all of them, not one by one | "A deployment's upgrades on one day are carried out at the same time." |
| C13 | Rule 4 with the example: 3 slots give a plan that closes the libz exposure (api 2.0.0, worker 2.0.0, libz 1.1.0). 2 slots leave it open, and with no such set the plan is allowed to take fewer slots | Rule 4 and the example paragraph |
| C14 | Slot sharing from stage 2 is still on top of rule 4: a set across several deployments of a non-plain ecosystem shares slots | stage-2 "Plans", unchanged |
| C15 | `as_of` on /exposures and /summary: 0 and the highest day give 200. -1, highest+1, `1.5`, `x`, empty and a repeated parameter (conservative) give 422. The order is a bad `limit` before a bad `after` before a bad `as_of` | "an integer from 0 to the highest accepted `day`. Anything else is `422` … checked after `limit` and `after`" |
| C16 | End-of-day view: a request with `day` = as_of is counted, and one with day = as_of+1 is not. The `version` and `via` are as then. A closed exposure that is open on an earlier day shows | "after every request whose `day` was at most `as_of`, and nothing later" |
| C17 | `exploited` iff exploited_day ≤ as_of; `overdue` iff as_of > fix_by, at both boundaries | the two flag sentences |
| C18 | Summary with as_of: `day` = as_of, counts from those exposures, `risk` with day-as_of weights (§11), all equal to a model | "The summary's `day` is `as_of` …" |
| C19 | /exposures with as_of plus `ecosystem`, `limit`, `after` and the other filters works as without it. Paging over a past day is stable | "Every other query parameter of `GET /exposures` applies as without `as_of`." |
| C20 | /deployments/{id}?as_of: criticality and windows as then (after a change), the latest scan up to that day, `last_scan_day` null before the first scan. The same 422 rule. An unknown id gives 404 as before (the check order is recorded) | the `GET /deployments` paragraph |
| C21 | An as_of read changes nothing: it does not move the highest day, and a later write on the same day still passes. A team token sees only its own team's deployments and exposures with as_of, the same as without it | "with the same rule"; access rules of §10 unchanged |
| C22 | Stage-2 import: I export from stage-2/ myself, then import into stage-3. Releases show `requires: []`, ecosystems are kept, a key replay gives the byte-equal first answer, and a lower day is stale_time | "Upgrades" |
| C23 | After a stage-2 import, as_of below the document's highest day gives 422, and as_of = that day gives 200 | "After such an import, `as_of` must also be at least the highest `day` …" |
| C24 | A stage-1 export is still accepted (stage-2 rule carried), and stage-3's own export round trips, including requires and the past | carried rules |
| C25 | Starting policy (PLAN_POLICY=baseline), compared with my model by the Spec Tester's driver on my own seeds: oldest version that closes and rule 3 allows; pass over; walk again after an add; when a walk adds nothing, the first exposure with a closing set of fewest upgrades, then walk again; stop | "A starting policy" |
| C26 | Restart: as_of reads for every past day equal before and after a hard kill. Requires and key records survive | §2 + reading the past |
| C27 | Parallel: 20 identical keyed releases with requires give one result. 50 in flight with as_of reads at full volume are each under 1 s | §12 + time limit |
| C28 | Dashboard and every stage-1/2 rule hold (tests unchanged, failures traced to DECISIONS lines) | first paragraph |

## The 8 planned bugs, mapped to the RULES.md planted-bug rows (Lead, 227ab26)
Each bug breaks one rule and is planted after the gate. PB2 ("at most once" dropped) is out, and PB7-alt takes its place on S3-19.

| Row | PB | Kind | Planned slip | The row's example that must catch it |
|---|---|---|---|---|
| S3-02 | PB1 | boundary | `requires` limit off by one: 11 entries accepted | app 1.0.1 with 11 entries on day 7 → 422, nothing released, highest day not 7 |
| S3-12 | PB3 | ordering | `via` names every package that requires it (mid too), or names app twice | diamond app→mid→libz, app→libz: (d1,L1) via ["app"] |
| S3-19 | PB7-alt | rule 3, second half | the "every requirement on an upgraded package" check dropped: libz moves to 1.1.0 and breaks api's requirement | slots 5 → `upgrades: []` under every policy |
| S3-23 | PB7 | upgrades together | requirements checked one upgrade at a time, not on the state after the set, so with 2 slots the plan holds part of the set | 2, 1 and 0 slots → `upgrades: []` |
| S3-30 | PB4 | as_of time | a request with `day` = as_of left out (`<` for `<=`), or the next day let in | as_of 3/4 show version 1.0.0/1.0.5, via ["api"]/["libz"]; as_of 11 open, 12 closed |
| S3-32 | PB5 | as_of time | `overdue` worked out against the highest accepted day, not as_of | fix_by 9: as_of 9 false, 10 true, 3 false |
| S3-37 | PB6 | past after restart | the end-of-day history for one record kind (scans) not journalled, so after a hard kill as_of shows today's version | S3-30..36 answers equal after the kill; export/import round trip |
| S3-39 | PB8 | rejected input / import | the as_of floor after a stage-2 import not enforced | as_of 8 and 0 → 422 on all three reads; 9 → 200 |

S3-14 (an empty `via` in a cycle) stays high-risk with no planted bug. I audit it as C9.

**Spare bugs:**
- `as_of` checked before `limit` (C15);
- `last_scan_day` taken from the newest scan instead of the latest scan up to as_of (C20);
- a check split from its write, so 20 parallel releases with requires give two 201s (C27).

## Notes
- Questions of reading go to DECISIONS.md. Where it is silent, I take the conservative reading and name it in my report.
- The shipped stage_3 checks run only through the harness. I do not read their source.
