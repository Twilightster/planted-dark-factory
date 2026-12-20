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
