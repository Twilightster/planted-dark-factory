# Reviewer prep: stage 2 (from spec/stage-2.md only; no product code opened)

**Gate tool:** `.venv\Scripts\python.exe -m harness run --track exposure --repo <fresh clone> --stage 2 --out checks-c10\<new>`. The stage 1 line and the stage 2 line must both read pass, and I quote both. If stage 1 fails, the gate fails, whatever any other line says.

**Gate container:** built once from `stage-2/` per its RUN.md and run with `--network none`. The team tests for stage 2 and the stage 1 team tests (`tests/stage-1`, unchanged) run inside it. Then `docker kill` and `docker start`, after which every record must still be there.

**Loss:** `tools/loss.py --world 2` plays world_2 quarters (72627b7). As in stage 1, the measurement compares PLAN_POLICY unset with the starting policy, three default-size seeds and one largest-size seed, all picked by me.

**Always checked:**
- §2: a declared body over the limit is refused within seconds, even when the rest never arrives.
- §2/§12: every record kind survives a kill. That now includes yanks, freezes, key records for both, and the state after a stage-1 import.

## Audit list (check | sentence of stage-2.md it tests)

| # | Check | Sentence |
|---|---|---|
| B1 | `ecosystem` is optional on a release, an advisory and a scan entry; missing means `plain`; `"npm"`, `""`, `null`, `1` and `"Plain"` give 422 | "Without it, the package is in `plain`. Any other value is `422 validation_failed`." |
| B2 | `libz` in wren and `libz` in crane are separate packages. Release both at the same version: no `already_released`. An advisory on one opens nothing on the other. A deployment can run both | "A package is its ecosystem and its name together … A deployment may run both." |
| B3 | Every record carries `ecosystem` beside `package`, also for plain when the request left it out: release, advisory, deployment packages, exposure, plan upgrade, yank | "Every record that names a package carries its ecosystem beside it" |
| B4 | A deployment's packages are ordered by ecosystem, then name, as strings. Example: `crane z`, `heron a`, `plain a`, `wren a` | "in order of ecosystem name, then package name" |
| B5 | `GET /exposures?ecosystem=heron` lists only heron exposures. `ecosystem=` (empty), `ecosystem=npm` and `ecosystem=Heron` give 422. It works with limit and after | "`GET /exposures` takes one more optional query parameter, `ecosystem` … Any other value is `422`" |
| B6 | Version grammar per ecosystem, accept and refuse. A plain grammar in heron is fine (`1.2.3`), but `1.2` in plain is 422. In each ecosystem, 64 characters pass and 65 give 422 | "text that is not a version of the package's ecosystem, or is longer than 64 characters, is `422`" |
| B7 | A range's bounds are checked in the advisory's ecosystem, so a wren-only text in a heron advisory gives 422 | "A range's bounds are in its advisory's ecosystem." |
| B8 | wren order: `1.0.0-alpha < 1.0.0-alpha.beta < 1.0.0-alpha.1 < 1.0.0-beta < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0` (rule 3: a numeric identifier is *newer* than an alphanumeric one, the reverse of common semver). `1.0.0+a` and `1.0.0+b` are the same version. A numeric identifier with a leading zero (`1.0.0-01`) gives 422. An identifier `-` is allowed | wren rules 1-4 |
| B9 | heron order: `1.0.dev0 < 1.0a1 < 1.0b1 < 1.0rc1 < 1.0 < 1.0.post1`. `1.0` = `1.0.0` = `1.0.0.0.0` (the same version). `1!0.1 > 9.9`. Six release numbers give 422. `1.0a1.post1` (two suffixes) gives 422. `1.0.a1` gives 422 | heron rules 1-4 |
| B10 | crane order: `1.0~rc1 < 1.0 < 1.0a < 1.0.1 < 1.0+b`. `1.2` = `1.2-0` = `0:1.2`. `1:0.1 > 9.9`. `1.010` = `1.10` (leading zeros allowed). A 10-digit run gives 422. The upstream must start with a digit. `1.2-` gives 422 | crane rules |
| B11 | "Same version" everywhere. Releasing `1.0` then `1.0.0` in heron gives `409 already_released`. A scan reporting `1.0.0` for a release `1.0` counts as released. A range with fixed `2.0` excludes a running `2.0.0`. Introduced ≥ fixed is judged by the order (heron `2.0` vs `2.0.0` → 422) | "every rule about a released version means the same version, not the same text" |
| B12 | Records keep the written text: a release as released, ranges as published, deployment packages and exposure version as the latest scan wrote them, and the upgrade version as the plan wrote it (the release's text) | "Records keep a version as the request that gave it wrote it" |
| B13 | Slots: upgrades of one non-plain package to the same version share one slot on any number of deployments, while plain takes one slot per upgrade. The spec example: heron libz 2.0 on d1-d3 is 1 slot, 2.1 on d4 a 2nd, crane libz 2.0 a 3rd | "Plans" |
| B14 | Same version written differently counts as one slot, since the plan writes the release text. Check the plan never mixes `2.0` and `2.0.0` | "Plans" + "the same version" |
| B15 | Rule 4 by slots: with slots=1, heron upgrades on many deployments all fit into that one slot, and the plan must not stop at one upgrade if others can share it | rule 4 restated |
| B16 | Yanks: 200 body with the release text as released (a yank of `2.0.0` names `2.0`); not released → 409 unknown_release; second yank → 409 already_yanked, also when written differently; key replay; feed only (team, scanner and ops get 403, the conservative reading of "POST /yanks feed") | "Yanked releases" |
| B17 | After a yank no plan targets the release. The starting policy picks the next oldest closing version. A scan reporting a yanked version is accepted | "From the yank on, no plan upgrades to the yanked release … A scan may still report a yanked release." |
| B18 | Freezes: 201 echo; team own deployment ok, other team's → 404, unknown → 404; `from < day` → 422; `until < from` → 422; from = day and until = from are ok; ops ok; feed/scanner 403; key replay; stale_time | "Freezes" |
| B19 | A frozen deployment gets no upgrade on days from..until inclusive, even inside its windows. It gets upgrades again on until+1. Several freezes add up | "A deployment is frozen on every day from `from` to `until` of each of its freezes." |
| B20 | Stage-1 import: a stage-1 export, made by running stage-1/ myself, is accepted. Every package becomes `plain`, reads match, and a key replay gives the first answer exactly. The highest day continues, so a lower day gets stale_time. A tampered stage-1 document gives 422 with no change | "Upgrades" + §13 |
| B21 | Stage-2's own export and import round trip, including yanks, freezes and ecosystems | §13 |
| B22 | Dashboard: `GET /dashboard` gives 200 with no token and loads nothing from another host (no external src/href) | "Dashboard" first paragraph |
| B23 | Dashboard states, in a real browser at 1280 and 390 px wide, with a picture of each: before open (no summary-*/exposure-* visible), a wrong token (error visible, no fleet), open (5 summary values equal GET /summary as plain integers), the filter (rows = first 50 of GET /exposures?ecosystem=), and refresh after a change (new values without reload, token and filter kept). Each row's package/version/due/state is checked against the API, with state precedence exploited > overdue > open | testid table |
| B24 | Dashboard measured: no sideways scroll at 390 px, text contrast ≥ 4.5:1, visible focus, the input labelled. Fleet beyond 50 rows: the page states that only the first 50 are shown. A long list has named columns | Reviewer brief |
| B25 | Starting policy (PLAN_POLICY=baseline) = §14 with ecosystems, slots, freezes and yanks. It takes the oldest closing version that keeps the plan within slots; an exposure with no such version is passed over and the walk continues to the end. The upgrade names the release text. Driver/model comparison with my own seeds | "A starting policy" |
| B26 | All stage 1 rules still hold (stage-1 tests unchanged, run against stage-2) | first paragraph |
| B27 | Parallel requests: 20 yanks of one release at once → one 200; 20 POST /plans for one day → one 201; 20 freezes with the same key → identical answers | §12 + parallel |
| B28 | Restart keeps every new record kind: yank, freeze, ecosystems, their key records, and the imported stage-1 state | §2 |

## The 8 planted bugs (one rule each, planned now and planted after the gate)

| PB | Rule | Planned slip |
|---|---|---|
| PB1 | B9 heron order | `.post` ranked below no suffix, i.e. `1.0.post1 < 1.0` (swap the two ranks) |
| PB2 | B8 wren order | rule 3 reversed for mixed identifiers: a numeric identifier taken as older than an alphanumeric one, so `1.0.0-alpha.1 < 1.0.0-alpha.beta` |
| PB3 | B10 crane order | `~` treated as newer than the end of a run, so `1.0~rc1 > 1.0` |
| PB4 | B11 same version | a release compared by text: heron `1.0` then `1.0.0` accepted as a second release (no `already_released`) |
| PB5 | B13 slot counting | each upgrade counted as one slot, as in plain, for every ecosystem (the plan stops short) |
| PB6 | B16/B17 yanks | a yank not counted in the plan: the yanked release can still be a target; or the yank not journalled, so it is lost after a restart |
| PB7 | B19 freezes | `until` exclusive (`day < until`), so a deployment is upgraded on its last frozen day |
| PB8 | B20 stage-1 import | stage-1 key records dropped on import, so a repeat of a pre-export call is no longer replayed |

Spare in case one of the eight cannot be planted cleanly: a parallel race on yanks, with the check split from the write so two 200s slip through.

## Notes
- The dashboard needs a real browser. I will check for Playwright or a Chromium on this machine before the audit; if none can be run offline, I will say so to the Lead rather than guess.
- Questions of reading go to DECISIONS.md. Where it is silent I take the conservative reading and name it in the report.
