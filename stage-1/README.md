# Exposure — stage 1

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
| `app/versions.py` | versions, ranges and package names (§3) |
| `app/exposures.py` | open, close, fix-by, weight, summary (§9, §11) |
| `app/planner.py` | plan policies; `PLAN_POLICY=baseline` is the §14 starting policy |
| `app/transfer.py` | export and import with a checksum (§13) |
| `tests/` | unit tests |

## Durability

Every accepted request is one journal line, written and synced before its response is
sent. At start the snapshot is read and the journal replayed, so a kill at any moment
loses nothing that was answered. See `RUN.md` for commands.
