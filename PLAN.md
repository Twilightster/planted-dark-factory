# PLAN — exposure track, result-c10

## Job hand-in rules and folder layout (copied word for word from the job message)

> Build all four stages of the track below, coordinating the other seats and keeping every stage in its own complete, buildable folder. The seats in this room are Lead, Spec Tester, Builder and Reviewer. The Timekeeper in this room is the watch program of this factory; it writes only when the room has gone quiet.  Workspace root: C:\Users\HP\Desktop\df26\c10 Kickoff package: C:\Users\HP\Desktop\df26\starfield-buildathon-2026 Track: exposure Result repository: C:\Users\HP\Desktop\df26\c10\result-c10  Specs: C:\Users\HP\Desktop\df26\starfield-buildathon-2026\challenges\exposure\spec\stage-1.md to stage-4.md. Build each stage from its own spec, starting from the previous stage's code. Do not open a later stage's spec, or that stage's simulator under challenges\exposure\test, until the stage before it is complete, and do not change a stage folder once the next spec is open. Keep every seat busy within the current stage.  Folder layout in the result repository: stage-1/, stage-2/, stage-3/, stage-4/. Each holds a complete service with its own Dockerfile, RUN.md and source, and carries the previous stage forward. Any language is fine.  Checks: from the kickoff package folder run .venv\Scripts\python.exe -m harness run --track exposure --repo C:\Users\HP\Desktop\df26\c10\result-c10 --stage N --out C:\Users\HP\Desktop\df26\c10\checks-c10\<a new folder name> Use this default mode for every check; the isolated mode does not work on this machine. Read the line for each stage and the 'claimed stage' line; the line for stage N+1 is the overshoot check and is expected to fail. The shipped checks are a small part of the graded suite: build to the spec, never to the tests. Run one check at a time.  Each stage is also scored by the loss of simulated quarters, as its spec defines. The stage's simulator is challenges\exposure\test\world_N.py. The event scores each stage on three held quarters from fresh seeds (from stage 3 on, of several of the simulator's profiles). A stage's score is how far the service's loss lies from the starting policy's loss toward no loss at all, so a lower loss scores higher, up to a ceiling the organizers have not published. Stage N counts N of 10. A quarter is worth nothing if the service breaks a rule of the spec, answers after the time limit, or reports something different from what it was told, and every failed check of the graded suite scales the stage's score down. Aim for the lowest loss you can reach in each stage without breaking any rule of the spec.  Nobody will answer questions during the run. Finish with RUN_REPORT.md in the result repository.

## Stages

| # | Folder | Spec | Status |
|---|---|---|---|
| 1 | stage-1/ | spec/stage-1.md | PASSED — verdict 9363742 on 90a0d3c (stage-1 = fc05056) |
| 2 | stage-2/ | spec/stage-2.md (opened 21:17 after stage 1 pass) | PASSED — verdict 6c5820c on 1e0bd11 (stage-2 = 4ee3e91) |
| 3 | stage-3/ | spec/stage-3.md (opened 23:58 after stage 2 pass) | PASSED — verdict 91bd7f6 on b6502d8 (stage-3 = 61e9abc) |
| 4 | stage-4/ | spec/stage-4.md (not opened) | not started |

Each stage: tests + RULES rows (Spec Tester) | build in rule groups (Builder) | reference model + driver (Spec Tester) | gate -> rule audit + loss improvement (90 min, >=3 measured ways) -> planted bugs (8, 4 per message) -> measure both versions -> verdict (Reviewer).

Standing rules for every stage: the service builds and runs from a clean container with outbound network turned off; standard library preferred, any dependency vendored into the repo; no calls to outside services; tests and fixtures that came with the job are never changed. Team tests live in `tests/stage-N/` at repo root (not inside the stage folder's runtime path requirements).

## Stage 1 — done when (taken from spec/stage-1.md alone)

1. `stage-1/` holds Dockerfile, RUN.md and source; the image builds, starts with `-e PORT=<port>`, `GET /health` is 200 within 60 s, no outbound network at run time (§2).
2. State survives a container kill without shutdown: every sent response stays true, including idempotent repeats (§2, §12).
3. `POST /_test/reset` (204, invalid body 422 and no change), `GET /_test/export`, `POST /_test/import` (204; foreign document 422 and no change; behaves as exporter) (§4, §13).
4. Error shape, check order token → permission → path ids → body → repeated key → stale_time → state; unknown body fields 422 (§4).
5. Auth: 401 unauthenticated / 403 forbidden per caller table; other team's deployment is 404 for a team; `POST /tokens` rules incl. exactly one of role/feed/scanner + team_id, token_taken, old token unknown (§5).
6. Days: stale_time 409 below highest accepted day; highest day rises only on 200/201 (§3).
7. Versions, ranges (introduced older than fixed), names, ids validated exactly as §3; numeric component comparison.
8. Releases 201 / already_released; advisories 201 / already_exists / 1..10 ranges / severity 0..100 / likelihood 0..1000; exploited 200 / already_exploited; GET advisory (§6, §7).
9. Scans replace the package list, duplicate package 422, unknown_release 409; GET deployment shape, package order, last_scan_day; changes take effect from their day, never move an open exposure's fix_by (§8).
10. Exposures open/close per rule 2 via scans and publication; reopen is a new exposure; fix_by bands 7/30/90/180; exploited, overdue; GET /exposures ordering, filters, limit 1..500 default 100, after cursor, has_more, 404/422 cases (§9).
11. Plans: 201, slots 0..1000, rules 3 and 4 of §1, one per day (already_planned), changes nothing a deployment runs (§10).
12. Summary: day, open_exposures, overdue, exploited_open, risk = sum of weights on that day (§11).
13. Idempotency-Key required (1..200 chars) on the seven POSTs; scoped to caller across token changes; repeat returns first response incl. refusals; different body or path 409 idempotency_key_reuse; recognised before stale_time and after restart (§12).
14. Concurrency: up to 50 requests in flight, each answered within 1 s (10 s for reset/import) at full data volume (§2).
15. Harness default-mode check of stage 1 reports stage 1 passed and `claimed stage: 1`.
16. Plan loss on world_1 quarters measured for the starting policy (§14) and for the improved policy; the improved one is lower and breaks no rule.

## Stage 2 — done when (taken from spec/stage-2.md alone)

1. `stage-2/` is a plain copy of stage-1 carried forward (Dockerfile, RUN.md, source, no .git/data/caches); stage-1/ is not edited again; harness default mode reports stage 1 and stage 2 passed and `claimed stage: 2`.
2. Ecosystems: `ecosystem` optional on a release, an advisory and each scan package entry, default `plain`, any value other than plain/wren/heron/crane is 422; a package is ecosystem + name; every record naming a package carries `ecosystem` beside it; deployment `packages` ordered by ecosystem name then package name (strings, §3); `GET /exposures?ecosystem=` filters, other value 422.
3. Versions: the plain, wren, heron and crane grammars and orders exactly as written; text that is not a version of the package's ecosystem, or longer than 64 characters, is 422; range bounds are in the advisory's ecosystem; "the same version" means neither is older (all rules, incl. already_released, use it); records keep the version text as the request that gave it wrote it.
4. Plans: upgrades of one wren/heron/crane package to the same version share one slot across deployments; each plain upgrade takes its own slot; rules 3 and 4 of §1 count slots.
5. Yanks: `POST /yanks` (feed), optional ecosystem, 200 naming the release as released; 409 unknown_release, 409 already_yanked; Idempotency-Key as §12; from the yank on no plan upgrades to it; a scan may still report it.
6. Freezes: `POST /freezes` (team own deployments, ops), 201; `from` >= `day`, `until` >= `from`; unknown or other team's deployment 404; Idempotency-Key as §12; no upgrade of a deployment on a day it is frozen, whatever its windows.
7. `POST /_test/import` also accepts a stage-1 export: every package plain, the quarter continues, a response completed before the export is repeated exactly.
8. `GET /dashboard`: no token, served by the service, loads nothing from another host; every data-testid in the table with its behaviour (open, refresh keeping token and filter, error with no fleet shown, five summary fields as decimal integers, ecosystem select with five options, first 50 exposures of the chosen ecosystem in order, row package/version/due/state); nothing summary-* or exposure-* visible before a successful open.
9. Starting policy per "A starting policy" (§14 in ecosystems, slots counted as in Plans, no frozen deployment, no yanked release, oldest version that closes and keeps slots within `slots`, else pass over and walk to the end, names the release as released) selectable as PLAN_POLICY=baseline.
10. Every stage-1 rule still holds where stage 2 does not change it (restart, idempotency incl. the new POSTs, check order, 50 in flight within 1 s at full volume); tests/stage-1 run unchanged against stage-2 pass except where the stage-2 text changes a rule, each such case one line in DECISIONS.md quoting the sentence.
11. Plan loss on world_2 quarters measured for the starting policy and for the improved policy; the improved one is lower and breaks no rule.

## Stage 3 — done when (taken from spec/stage-3.md alone)

1. `stage-3/` is a plain copy of stage-2 carried forward (Dockerfile, RUN.md, source, no .git/data/caches); stage-2/ is not edited again; harness default mode reports stages 1, 2 and 3 passed and `claimed stage: 3`.
2. Requirements: a release may carry `requires`, a list of up to 10 requirements, each naming another package of the same ecosystem and a range of its versions (ranges as §3, in the ecosystem's order); a package other than the release's own, at most once per release; the package need not have a release yet; the release record always shows `requires`, `[]` when there is none; anything else is 422.
3. "requires" / "holds" as defined; a package is top-level when no other package the deployment runs requires it; every exposure carries `via`: the top-level packages reaching the exposure's package by following requirements between packages the deployment runs (itself when top-level), by package name, in package order, no repeats, `[]` when none reaches it.
4. Plans: rule 3 third sentence (after a deployment's upgrades are carried out together, every requirement of an upgraded package holds, and every requirement on an upgraded package); rule 4 replaced (fewer than `slots` slots only when no set of upgrades of one deployment that rule 3 allows to be added together would close an open exposure); a deployment's upgrades on one day are carried out at the same time; the libz/api/worker example holds with three slots and with two.
5. `as_of` on `GET /exposures` and `GET /summary`: an integer from 0 to the highest accepted `day`, anything else 422 validation_failed checked after `limit` and `after`; the fleet at the end of that day (exposures open then with their `version` and `via` then; `exploited` iff exploited_day <= as_of; `overdue` iff as_of > fix_by; summary `day` = as_of, counts and `risk` from those exposures with weights on that day); every other query parameter applies as without `as_of`.
6. `GET /deployments/{id}?as_of=`: same rule; criticality and windows it had then, what its latest scan up to that day reported, that scan's day as `last_scan_day` (`null` when none).
7. `POST /_test/import` also accepts a stage-2 export: releases require nothing, ecosystems kept, the quarter continues, a response completed before the export is repeated exactly; after such an import `as_of` below the highest `day` the document records is 422.
8. Starting policy per stage-3 "A starting policy" (rule-3-allowed upgrades only, oldest version that closes and rule 3 allows, pass over, walk again after an add; when a walk adds nothing, the first exposure a set of upgrades of its deployment closes, add such a set with the fewest upgrades, walk again; stop when none) selectable as PLAN_POLICY=baseline.
9. Every stage-1 and stage-2 rule still holds where stage 3 does not change it (restart incl. the past, idempotency, check order, 50 in flight within 1 s at full volume, dashboard); tests/stage-1 and tests/stage-2 run unchanged against stage-3 pass except where the stage-3 text changes a rule, each such case one line in DECISIONS.md quoting the sentence.
10. Plan loss on world_3 quarters (its profiles) measured for the starting policy and for the improved policy; the improved one is lower and breaks no rule.

