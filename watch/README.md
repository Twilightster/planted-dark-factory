# watch/ — the Timekeeper's program

The Timekeeper seat has no model. It is this program, running on the owner's machine beside
BAND. It was fixed before the dispatch and not changed during the run.

| File | What it is |
|---|---|
| `factory_watch_v12.py` | The program. Standard library only; it calls the `band` command line and `git`. Last changed 17 December 2026, three days before the submitted run. SHA-256 `d0ee6b0dd19942185651bd884e63124ed7cfb70e41192946760be6e49c5cabe0` |
| `00-0k-5-watch.bat` | The script that started it for the submitted run, with the arguments used |
| `c10-watch.log` | Its log from the submitted run, from its start to four hours after the run ended. Times are local, UTC+1; `room.json` is in UTC |
| `setup/` | The scripts that created the seats, named the room and posted the dispatch, as run, with their output. They hold paths of our machine |
| `monitor/` | Read-only scripts we looked at the run with from outside the room |

## What it does

Once a minute:

1. It asks BAND for each seat's status. A seat that is bound to the room but disconnected is
   restarted, so BAND delivers its pending message again.
2. It reads the time of the last commit and the last file change in the shared folder, and
   when each seat was last active.
3. **A long turn with no commit.** When a seat has been in a turn for 60 working minutes with
   no new commit, that turn is interrupted once, so the seat commits and reports. A pause in
   which no seat worked does not count toward the 60 minutes.
4. **A silent room.** When the folder and every seat have been quiet for 45 minutes and no
   closing report exists, it posts one fixed nudge to the Lead as the Timekeeper seat, and
   one to every seat 15 minutes later. The two texts are in `mandates/timekeeper.md`.
5. **A lost report.** When no seat is in a turn and the folder has been quiet for 12 minutes,
   it restarts every seat's session, at most twice, 15 minutes apart, and posts nothing.

It writes nothing into the repository, never posts as the human owner, and names no task,
stage or rule in anything it sends. It stops when a file named `STOP` appears beside its log.

## In the submitted run

The program started at 19:06:22 on 20 December, 46 seconds before the dispatch, and checked
the room once a minute. The run ended at 08:16 on 21 December; the log was copied at 12:39,
with the program still running and the room idle. The log holds three failed status queries
(03:12:01, 03:12:03 and 04:04:11, when the BAND daemon was busy) and no action at all: no
restart, no interrupt, no nudge. The room confirms it: the Timekeeper sent no message.

## The monitoring scripts

`monitor/` holds what we used to follow the run without touching it: a script that dumps the
room's messages when a flag file appears, a scan of the room for permission requests and
error entries (`c10scan.py`), and a count of tokens per session from the harness's own logs
(`ctxcheck.py`). They read; they send nothing to the room and write nothing into the result
repository.
