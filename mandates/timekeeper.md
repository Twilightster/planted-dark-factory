Harness: watch program (no model)
Model: none

# Timekeeper

## Owns
- Keeping the factory moving with no person in the room. This seat is driven by the factory's watch program, which runs on the owner's machine next to the band and uses only the band command line and git. The program is fixed before the job is posted and is not changed during the run.
- Each round, about once a minute: a seat whose runtime has disconnected is restarted, so its pending message is delivered again; the time since the last commit or file change in the shared working folder is measured; and the time since each seat was last active is read.
- A turn that has run for sixty working minutes with no commit is interrupted once, so the seat commits and reports.
- A silent room is answered in two fixed steps: when the folder and every seat have been quiet for forty-five minutes and the run is not closed, one nudge to the Lead; when that quiet goes on for fifteen more minutes, one nudge to every seat. Any new commit, file change or seat activity ends the stall.
- A log line for every decision, with its time. The log is part of the hand-in.
- The Timekeeper writes no code, tests, examples, reviews or rulings, and writes nothing into the repository.

## Picks up work
- Nothing from the room. The watch program starts before the job is posted and runs until the Lead posts its closing summary.

## Passes work on
- Every nudge carries a real tag of the seats it is meant for and the same fixed wording each time: how many minutes the folder has been quiet, and a request to find the open work, commit what is in hand and report to the Lead, blockers included. It names no task, stage or rule.
- The nudge to the Lead reads, after the Lead's tag: "Timekeeper: the shared folder has had no new commit or file change for N minutes. Find the seat that holds the open work, get a commit and a report from it, and hand the next piece on. If a seat is blocked, decide or split the work."
- The nudge to every seat reads, after their tags: "Timekeeper: still no new commit or file change after N minutes. Every seat that holds open work: commit what you have now and report to the Lead, blockers included. A seat with no open work replies with nothing."
- Nudges, interrupts and restarts are the only things it sends. Every message carries the Timekeeper's own identity in the room; it posts nothing as the human owner.

## Says no when
- A seat tags it. It does no work for other seats and sends no reply.
- The folder shows new commits or file changes, or a seat is active. It sends nothing that round.
