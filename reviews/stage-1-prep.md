# Reviewer prep — stage 1 (from spec/stage-1.md only; no product code opened)

Gate tool: `.venv\Scripts\python.exe -m harness run --track exposure --repo <fresh clone> --stage 1 --out C:\Users\HP\Desktop\df26\c10\checks-c10\<new>` — stage 1 line must read passed; quote it.
Gate container: built once from `stage-1/` per RUN.md, `--network none`, tests run inside it / from a 2nd container on the same closed network; restart (`docker kill` then start) and records still there.

## Audit list (rule | spec sentence it tests)

| # | Check | Sentence (§) |
|---|---|---|
| A1 | /health 200 within 60 s, PORT env honoured | "`GET /health` returns `200` once the service is ready." §4; "Start to first healthy response 60 s" §2 |
| A2 | kill -9 after each kind of write: release, advisory, exploited, scan, change, token, plan, idempotency record, highest day all survive | "every response the service has sent stays true after it" §2; "A repeat is recognised after a restart" §12 |
| A3 | reset 204; invalid body (dup id, dup token, bad criticality 0/6, windows empty/dup/7, unknown team, extra field) 422 and state unchanged | §4 reset paragraph |
| A4 | error shape `{"error":{"code","message"}}` on every refusal | §4 |
| A5 | unknown field at top level and in nested objects (ranges item, packages item) → 422 | "a field that is not named for it is `422`" §4 |
| A6 | check order: bad token+bad body→401; team on ops path→403 before 404/422; unknown path id before body 422; body 422 before key 422; key repeat before stale_time; stale before state 409 | "checked in this order" §4 |
| A7 | 401 missing/unknown token; 403 per caller table for every endpoint; team GET other team's deployment → 404 | §5 |
| A8 | POST /tokens: exactly one of role/feed/scanner+team_id; both/none →422; unknown team 404; current or old token of any caller → 409 token_taken; old token then 401; new works; reply has no token | §5 |
| A9 | stale_time: day < highest → 409 changing nothing; equal day accepted; highest rises only on 200/201 (a 409/422 with high day does not raise it) | §3 Days |
| A10 | version grammar: leading zero, 10 digits, `1.2`, `1.2.3.4`, `v1.2.3`, spaces, non-string → 422; `0.0.0` ok; numeric compare 1.10.0 > 1.9.0 | §3 Versions |
| A11 | range: null bounds; introduced ≥ fixed → 422; v==introduced inside, v==fixed outside | §3 Ranges |
| A12 | package regex (64 chars max, leading `-`, upper case), id regex (65 chars, `/` char) | §3 Names |
| A13 | release 201 + already_released 409 | §6 |
| A14 | advisory 201 body shape; already_exists; ranges 0 / 11 → 422; severity 101, likelihood 1001, booleans as ints → 422; package without release ok | §7 |
| A15 | exploited 200 then already_exploited 409; GET advisory ops only | §7 |
| A16 | scan replaces list; [] runs nothing; dup package 422; unreleased version 409 unknown_release; last_scan_day null first | §8 |
| A17 | GET deployment shape, packages in package (string) order | §8 |
| A18 | change needs ≥1 of criticality/windows; new values from its day on in record, weights, later plans; open exposure fix_by unchanged | §8 |
| A19 | exposure opens via scan and via publication; closes on scan out of range; reopen = new opened_day/fix_by | §9 |
| A20 | fix_by bands at 90/89/70/69/40/39; overdue when highest day > fix_by (not ≥) | §9 |
| A21 | GET /exposures order (deployment_id, advisory_id, string compare), limit 1..500 default 100, after cursor exclusive, has_more, unknown/foreign deployment_id 404, bad limit/after 422 | §9 |
| A22 | plan 201; slots 0..1000; rule 3 (windows d mod 7, runs package, released newer, ≤ slots, ≤1 per deployment+package); rule 4 (fewer than slots only when nothing else closes an open exposure); already_planned; plan changes no runs | §1 r3 r4, §10 |
| A23 | summary fields; risk = Σ crit×sev×(10 if exploited_day≤d)×(5 if d>fix_by) at highest day | §11 |
| A24 | Idempotency-Key required on 7 POSTs, 1..200 chars (0, 201 → 422); same key+body replays status+body incl. refusal; different body or path → 409 idempotency_key_reuse; caller-scoped across token rotation; recognised before stale_time | §12 |
| A25 | export → reset → import: behaves as exporter (exposures, highest day, key replays); foreign doc 422 no change | §13 |
| A26 | 50 in flight at full data volume, each < 1 s | §2 limits |
| A27 | body declared larger than sent (Content-Length lie / huge declared length) refused or dropped within seconds, server still answers others (conservative reading: no byte limit is stated; the 1 s per-request limit and 50 in flight apply) | §2 |
| A28 | world_1 loss: starting policy vs build, own seeds; driver vs reference model | §11, §14 |

Own probes (≤5): P1 two parallel POST /plans same day, different keys → exactly one 201. P2 same Idempotency-Key fired twice in parallel → one effect, same response. P3 token rotation, then replay of a key used with the old token. P4 scan, publish advisory, scan same day back out (open+close same day). P5 POST /tokens racing two callers for the same new token → one 409.

## Planted bugs (8; one rule each)

| PB | Rule | Bug to plant |
|---|---|---|
| PB1 | fix_by band boundary §9 | severity 90 gets +30 (`>= 90` → `> 90`) |
| PB2 | numeric version order §3 | compare versions as strings (1.10.0 < 1.9.0) |
| PB3 | range upper bound exclusive §3 | `v < fixed` → `v <= fixed` (fixed version still exposed) |
| PB4 | highest day rises only on 200/201 §3 | a refused request (409/422) with a higher day raises highest day |
| PB5 | idempotency survives restart §12 | keep replay records in memory only (lost after kill -9) |
| PB6 | one plan per day under concurrency §10, §1 | drop the lock/transaction between "day already planned?" check and insert |
| PB7 | unknown nested field → 422 §4 | accept an extra key inside a `ranges` item |
| PB8 | overdue strictly after fix_by §9/§11 | `day > fix_by` → `day >= fix_by` (overdue flag and ×5 weight) |

Alternates if one proves unplantable: reopened exposure keeps old opened_day (§9); key repeat checked after stale_time (§12); `after` cursor inclusive (§9).
