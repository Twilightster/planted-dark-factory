# DECISIONS (question | choice | reason)

- Language/stack for the service? | Python 3.12 standard library (http.server ThreadingHTTPServer + sqlite3 or fsync'd journal), base image python:3.12-slim | job: any language; standing rule prefers standard library, nothing to vendor.
- Where do the team's own tests and tools live? | `tests/stage-N/` and `tools/` at repo root, never inside a stage folder's runtime | stage folders stay a clean service; shipped tests are run unchanged from the kickoff package.
- Builder idle while tests are written? | Builder starts at once with group 1 (container, storage, reset, errors, auth) which no test reading can change | job: "Keep every seat busy within the current stage".
- Which mode for checks? | default (host) mode only, one check at a time, out dirs under C:\Users\HP\Desktop\df26\c10\checks-c10\<new name> | job text says isolated mode does not work on this machine.
- A27: a request that declares a long body and never sends it — what must hold? | The service must keep answering other requests within 1 s while it is stalled (per-connection read timeout); the stalled request itself may be dropped or answered 4xx, not judged by the 1 s limit | §2 limits apply to requests the client completes; conservative reading protects the 50-in-flight rule.
- Who measures quarter loss? | Reviewer builds tools/loss.py (drives world_1 quarters against a service URL, prints loss per seed) so the Builder's improvement and the final comparison use one tool | §14 + job: score is quarter loss.
