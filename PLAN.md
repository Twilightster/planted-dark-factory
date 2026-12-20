# PLAN — exposure track, result-c10

## Job hand-in rules and folder layout (copied word for word from the job message)

> Build all four stages of the track below, coordinating the other seats and keeping every stage in its own complete, buildable folder. The seats in this room are Lead, Spec Tester, Builder and Reviewer. The Timekeeper in this room is the watch program of this factory; it writes only when the room has gone quiet.  Workspace root: C:\Users\HP\Desktop\df26\c10 Kickoff package: C:\Users\HP\Desktop\df26\starfield-buildathon-2026 Track: exposure Result repository: C:\Users\HP\Desktop\df26\c10\result-c10  Specs: C:\Users\HP\Desktop\df26\starfield-buildathon-2026\challenges\exposure\spec\stage-1.md to stage-4.md. Build each stage from its own spec, starting from the previous stage's code. Do not open a later stage's spec, or that stage's simulator under challenges\exposure\test, until the stage before it is complete, and do not change a stage folder once the next spec is open. Keep every seat busy within the current stage.  Folder layout in the result repository: stage-1/, stage-2/, stage-3/, stage-4/. Each holds a complete service with its own Dockerfile, RUN.md and source, and carries the previous stage forward. Any language is fine.  Checks: from the kickoff package folder run .venv\Scripts\python.exe -m harness run --track exposure --repo C:\Users\HP\Desktop\df26\c10\result-c10 --stage N --out C:\Users\HP\Desktop\df26\c10\checks-c10\<a new folder name> Use this default mode for every check; the isolated mode does not work on this machine. Read the line for each stage and the 'claimed stage' line; the line for stage N+1 is the overshoot check and is expected to fail. The shipped checks are a small part of the graded suite: build to the spec, never to the tests. Run one check at a time.  Each stage is also scored by the loss of simulated quarters, as its spec defines. The stage's simulator is challenges\exposure\test\world_N.py. The event scores each stage on three held quarters from fresh seeds (from stage 3 on, of several of the simulator's profiles). A stage's score is how far the service's loss lies from the starting policy's loss toward no loss at all, so a lower loss scores higher, up to a ceiling the organizers have not published. Stage N counts N of 10. A quarter is worth nothing if the service breaks a rule of the spec, answers after the time limit, or reports something different from what it was told, and every failed check of the graded suite scales the stage's score down. Aim for the lowest loss you can reach in each stage without breaking any rule of the spec.  Nobody will answer questions during the run. Finish with RUN_REPORT.md in the result repository.

## Stages

| # | Folder | Spec | Status |
|---|---|---|---|
| 1 | stage-1/ | spec/stage-1.md | in progress |
| 2 | stage-2/ | spec/stage-2.md (not opened) | not started |
| 3 | stage-3/ | spec/stage-3.md (not opened) | not started |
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
