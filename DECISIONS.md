# DECISIONS (question | choice | reason)

- Language/stack for the service? | Python 3.12 standard library (http.server ThreadingHTTPServer + sqlite3 or fsync'd journal), base image python:3.12-slim | job: any language; standing rule prefers standard library, nothing to vendor.
- Where do the team's own tests and tools live? | `tests/stage-N/` and `tools/` at repo root, never inside a stage folder's runtime | stage folders stay a clean service; shipped tests are run unchanged from the kickoff package.
- Builder idle while tests are written? | Builder starts at once with group 1 (container, storage, reset, errors, auth) which no test reading can change | job: "Keep every seat busy within the current stage".
- Which mode for checks? | default (host) mode only, one check at a time, out dirs under C:\Users\HP\Desktop\df26\c10\checks-c10\<new name> | job text says isolated mode does not work on this machine.
- A27: a request that declares a long body and never sends it — what must hold? | The service must keep answering other requests within 1 s while it is stalled (per-connection read timeout); the stalled request itself may be dropped or answered 4xx, not judged by the 1 s limit | §2 limits apply to requests the client completes; conservative reading protects the 50-in-flight rule.
- Who measures quarter loss? | Reviewer builds tools/loss.py (drives world_1 quarters against a service URL, prints loss per seed) so the Builder's improvement and the final comparison use one tool | §14 + job: score is quarter loss.
- (Builder) Which requests keep their Idempotency-Key? | only those that reach the repeated-key check: a 401/403/404-path/422 answer stores nothing, stale_time and state refusals are stored | §4 order puts the body before the repeated key, so a body refusal never looked at the key.
- (Builder) When are two bodies "the same" for a retry? | equal as parsed JSON (key order and spacing do not matter) | a retry resends the same content; conservative reading of "same body".
- (Builder) POST /tokens: unknown team vs taken token, which first? | 404 not_found, then 409 token_taken; both after stale_time | both are state checks; the text names the unknown team first.
- (Builder) POST /tokens for a role: answer shape? | `{"token": {"role": "feed", "day": N}}`, mirroring the team example | the text shows only the team form.
- (Builder) Oversized or length-less body? | 422 validation_failed at once from Content-Length (2 MiB; 512 MiB for /_test/), connection closed | the text names no 413; nearest named error.
- (Builder) Storage? | in-memory state + snapshot.json + journal-<gen>.log, journal line fsynced before the response is sent; snapshot rewritten on reset/import and at start | every sent response survives a kill.
- (Builder) Unknown path / wrong method? | 404 not_found / 405 method_not_allowed, in the error shape | not settled by the text.
- (Builder) Duplicate member names inside one JSON object? | last one wins (standard parser) | not settled by the text.
