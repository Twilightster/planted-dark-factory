# Planted

**Team:** Factory Fortune (Yaman Aydogan)
**Track:** Exposure, Starfield Labs × BAND Dark Factory Hackathon, December 2026
**Reached:** stage 4 of 4. The job's checking tool reports stages 1 to 4 as `pass`, claimed stage 4.

Planted is a dark factory of four model seats and one program seat in a single BAND room. Its
rule is that a requirement is not done because a seat says so. For every risky rule of the
spec the Reviewer plants a bug on purpose, and the rule is done only when a test catches that
bug. In the submitted run the tests that came with the track caught 11 of the 32 planted bugs;
the tests the factory wrote for itself caught all 32.

The run took 13 h 07 min from the first to the last seat message, with one human message
(the dispatch) and no approval or rerun. Two seats ran on Claude Fable 5.2 (Builder, Spec
Tester) and two on Claude Opus 5.5 (Lead, Reviewer).

**A line we kept.** The product uses nothing from the simulator's code. The seats play the
simulator to measure and to compare ways; a quantity the spec does not give, such as how soon
a published advisory is usually exploited, is worked out by the service from its own records
while it runs. The organizers' last word on this before we submitted was to rely only on what
the spec states. `FACTORY.md` gives the reason and the cost under *Design choices*.

## How to read this repository

| Path | What it is | Written by |
|---|---|---|
| `FACTORY.md` | The factory: seats, setup, design choices and their cost, failed attempts, how bad work is caught, measured time and spend | team |
| `mandates/` | One mandate per seat: `lead.md`, `builder.md`, `spec-tester.md`, `reviewer.md`, `timekeeper.md` | team, before the run |
| `room.json` | Full session download of the room "Exposure c10", unchanged | BAND |
| `usage.json` | Output of `python -m harness usage` | kit tool |
| `stage-1/` … `stage-4/` | One complete service per stage: `Dockerfile`, `RUN.md`, `README.md`, `STATE.md`, `app/`, `tests/` | Builder |
| `RUN_REPORT.md` | The Lead's closing report: verdict commits, losses, planted bugs, decisions, open faults | Lead |
| `PLAN.md`, `DECISIONS.md`, `RULES.md` | The plan, 263 one-line rulings, and the rule ledger: per rule the examples, the planted bug and the test that caught it | Lead, with rows from the other seats |
| `TEST_PLAN.md`, `tests/` | The team's acceptance tests, one folder per stage, written from the job text, and the map from every rule to its tests | Spec Tester |
| `tools/` | Reference models and seeded drivers (`model_sN.py`, `drive_sN.py`), the loss tool, the plan checkers | Spec Tester, Reviewer |
| `reviews/` | The Reviewer's gate, audit, planted-bug, measurement and verdict files with raw output | Reviewer |
| `NOTES-builder.md`, `NOTES-lead.md`, `NOTES-spec-tester.md` | Working notes. `NOTES-builder.md` lists every planner way with the sentence of the spec it rests on and its measured loss | seats |
| `watch/` | The Timekeeper's program, its start script and its log from the run; `watch/setup/` holds the scripts that created the seats, `watch/monitor/` the read-only scripts we watched the run with | team |
| `measure/` | Our own measurement after the run, on seeds no seat used | team |

A short route through it:

1. `FACTORY.md` for the factory.
2. `RUN_REPORT.md` for what was built and what is still open.
3. `RULES.md` for any one rule: its sentence, the examples, the planted bug, the test.
4. `reviews/stage-N-*.md` for the gate, the audit, the planted bugs and the verdict of stage N.
5. `room.json` beside `git log`: every report in the room names the commit it delivered.

## Run a stage

Each folder runs on its own. For stage 4:

```sh
docker build -t exposure-s4 stage-4
docker run -d --name exposure-s4 -e PORT=8080 -p 8080:8080 exposure-s4
curl -s http://127.0.0.1:8080/health
```

The operations dashboard is at `http://127.0.0.1:8080/dashboard` (from stage 2 on); it asks
for the ops token. `stage-N/RUN.md` has the offline run, the settings and the commands without
Docker. The services use the Python standard library only.

## Checks we ran on this repository

| Check | Result |
|---|---|
| `python -m harness check <clone> --track exposure` | `ok — gates 1, 2 and the mandate part of gate 4 pass` |
| `docker build` of `stage-1/` and of `stage-4/` from the clone, run, `GET /health` | `{"status":"ok"}`, HTTP 200, for both |
| `python -m harness run --track exposure --repo <clone> --all` | every stage folder claims its own stage; `claimed stage: 4 on the shipped checks` |

All three ran on 21 December on a fresh clone of this repository. The Reviewer's stage-4
verdict had run the job's checking tool on a clean clone of the final commit during the run
(`reviews/`, verdict commit `2561bcc`).

Two notes for Windows. `harness check` reads `room.json` in the system code page unless
`PYTHONUTF8=1` is set, and then stops on a decoding error. The isolated mode of the kit stops
on a path error on our machine, so the seats and we used the default mode, as the dispatch
message says.

## Who wrote what

Everything up to commit `c5921b1` was written by the seats in the room: authors `Lead`,
`Builder`, `Spec Tester` and `Reviewer`, 398 commits, pushed without amending, rebasing or
squashing. The commits after it are ours and add only `README.md`, `FACTORY.md`, `LICENSE`,
`mandates/`, `room.json`, `usage.json`, `watch/` and `measure/`. Nothing under `stage-1/` …
`stage-4/` was changed by a person.

`README.md` and `FACTORY.md` were drafted with an AI assistant and reviewed by the team.

## Licence

MIT, see `LICENSE`.
