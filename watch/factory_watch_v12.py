#!/usr/bin/env python3
"""Factory watch: keeps an unattended BAND run moving with no human message in the room.

It runs on the factory owner's machine, started before the dispatch, and uses only the
band CLI and git. Every round it:

  1. Restarts any seat whose runtime for this room has disconnected (`band restart`);
     BAND then redelivers that seat's pending message, so the seat resumes its work.
  2. Measures how long the shared working folder has been quiet (last commit or last
     file change, whichever is newer).
  3. Escalates a quiet stretch in three fixed, generic steps:
       quiet >= Q minutes          -> one nudge to the Lead, posted as the Timekeeper seat
       still quiet Q+E minutes     -> one nudge to every seat, posted as the Timekeeper seat
       still quiet Q+2E minutes    -> interrupt every seat's active turn in this room, so the
                                      queued nudge is delivered; then the cycle starts over
     Any new commit or file change resets the stall.

It never writes into the repository and never posts as the human owner: every room message
it sends carries the Timekeeper seat as sender. Every decision is logged with a timestamp.

Usage (Windows PowerShell or cmd):
  python factory_watch.py --room <chat-id> --repo C:\\path\\to\\run --owner yaman.aydogan
  add --dry-run to log decisions without acting, --once for a single round.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
import sys
import tempfile
import time
from pathlib import Path

NUDGE_LEAD = (
    "{lead} Timekeeper: the shared folder has had no new commit or file change for "
    "{mins} minutes. Find the seat that holds the open work, get a commit and a report "
    "from it, and hand the next piece on. If a seat is blocked, decide or split the work."
)
NUDGE_ALL = (
    "{all} Timekeeper: still no new commit or file change after {mins} minutes. "
    "Every seat that holds open work: commit what you have now and report to the Lead, "
    "blockers included. A seat with no open work replies with nothing."
)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".band", ".msg-staging", ".venv"}


def now() -> float:
    return time.time()


def stamp() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Watch:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.band = a.band or shutil.which("band") or str(
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "jam" / "bin" / "band.exe")
        self.repo = Path(a.repo)
        self.log_path = Path(a.log)
        self.seats = [s.strip() for s in a.seats.split(",") if s.strip()]
        self.ids: dict[str, str] = {}
        self.stall_key: float | None = None   # activity time the current stall started from
        self.stage = 0                        # 0 none, 1 lead nudged, 2 all nudged, 3 interrupted
        self.stage_at = 0.0
        self.rounds = 0
        self.seat_seen: dict[str, float] = {}
        self.seat_state = {}
        self.np_key = None      # commit time the current no-post stall is tied to
        self.np_step = 0
        self.np_at = 0.0
        self.np_int_at = 0.0
        self.restart_at = 0.0   # last time this program restarted any seat
        self.np_failed = False  # recovery by restart already tried and logged for this stall
        self.last_quiet = 0.0

    # ---------- plumbing ----------
    def log(self, msg: str) -> None:
        line = f"{stamp()} {msg}"
        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:  # noqa: BLE001
            pass
        try:
            enc = getattr(sys.stdout, "encoding", None) or "ascii"
            print(line.encode(enc, "replace").decode(enc, "replace"), flush=True)
        except Exception:  # noqa: BLE001
            pass

    def run(self, args: list[str], timeout: int = 60) -> tuple[int, str]:
        try:
            p = subprocess.run(creationflags=NOWIN, args=[self.band, *args], capture_output=True, text=True,
                               timeout=timeout, encoding="utf-8", errors="replace")
            return p.returncode, (p.stdout or "") + (p.stderr or "")
        except Exception as e:  # noqa: BLE001
            return 99, f"{type(e).__name__}: {e}"

    def handle(self, seat: str) -> str:
        return f"{self.a.owner}/{seat}"

    def status(self, seat: str) -> dict | None:
        rc, out = self.run(["status", "--json", "--as", self.handle(seat)])
        if rc != 0:
            self.log(f"{seat}: status failed rc={rc}: {out.strip()[:200]}")
            return None
        try:
            return json.loads(out[out.index("{"):])["data"]
        except Exception as e:  # noqa: BLE001
            self.log(f"{seat}: status unreadable ({e}): {out.strip()[:200]}")
            return None

    def room_session(self, data: dict) -> dict | None:
        for hs in data.get("peer", {}).get("host_sessions", []) or []:
            if hs.get("room") == self.a.room:
                return hs
        return None

    def mention(self, seat: str) -> str:
        # band send requires plain @owner/handle mentions
        return f"@{self.handle(seat)}"

    def send(self, body: str) -> None:
        if self.a.dry_run:
            self.log(f"DRY send as {self.a.sender}: {body}")
            return
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as tf:
            tf.write(body)
            path = tf.name
        try:
            rc, out = self.run(["send", "--as", self.handle(self.a.sender), self.a.room,
                                "--body-file", path])
            self.log(f"send as {self.a.sender} rc={rc}: {body[:120]} | {out.strip().splitlines()[0][:200] if out.strip() else ''}")
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    # ---------- checks ----------
    def check_seats(self) -> None:
        for seat in self.seats + [self.a.sender]:
            data = self.status(seat)
            if not data:
                continue
            aid = data.get("peer", {}).get("agent_id")
            if aid:
                self.ids[seat] = aid
            hs = self.room_session(data)
            if hs is not None and hs.get("last_activity_at"):
                try:
                    self.seat_seen[seat] = float(hs["last_activity_at"]) / 1000.0
                except (TypeError, ValueError):
                    pass
            self.seat_state[seat] = "none" if hs is None else f"{hs.get('binding')}/{hs.get('presence')}"
            if hs is None:
                if seat != self.a.sender:
                    self.log(f"{seat}: no session bound to this room (state={data.get('state')})")
                continue
            if hs.get("binding") == "bound" and hs.get("presence") == "disconnected":
                self.log(f"{seat}: runtime disconnected in this room; restarting {hs.get('id')}")
                if not self.a.dry_run:
                    rc, out = self.run(["restart", "--as", self.handle(seat),
                                        "--host-session", str(hs.get("id"))], timeout=120)
                    self.log(f"{seat}: restart rc={rc} {out.strip()[:200]}")

    def last_activity(self) -> float:
        newest = 0.0
        try:
            p = subprocess.run(creationflags=NOWIN, args=["git", "-C", str(self.repo), "log", "-1", "--format=%ct"],
                               capture_output=True, text=True, timeout=30)
            if p.returncode == 0 and p.stdout.strip():
                newest = float(p.stdout.strip())
        except Exception:  # noqa: BLE001
            pass
        for root, dirs, files in os.walk(self.repo):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in files:
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(root, name)))
                except OSError:
                    pass
        return newest

    def interrupt_all(self, quiet: float = 0.0) -> None:
        for seat in self.seats:
            seen = self.seat_seen.get(seat)
            idle = (now() - seen) / 60 if seen else 999.0
            if idle < self.a.busy and quiet < self.a.long_quiet:
                self.log(f"{seat}: active {idle:.0f} min ago, not interrupted")
                continue
            data = self.status(seat)
            hs = self.room_session(data) if data else None
            args = ["runtime", "interrupt", "--as", self.handle(seat)]
            if hs and hs.get("id"):
                args += ["--host-session", str(hs["id"])]
            if self.a.dry_run:
                self.log(f"DRY interrupt {seat}: band {' '.join(args)}")
                continue
            rc, out = self.run(args, timeout=60)
            self.log(f"{seat}: interrupt rc={rc} {out.strip()[:200]}")

    def check_quiet(self) -> None:
        act = self.last_activity()
        quiet = (now() - act) / 60 if act else 0.0
        self.last_quiet = quiet
        if self.stall_key is not None and act > self.stall_key + 1:
            self.log(f"activity resumed after stall (quiet {quiet:.0f} min); reset")
            self.stall_key, self.stage = None, 0
        q, e = self.a.quiet, self.a.escalate
        if quiet < q:
            return
        if self.stall_key is None:
            self.stall_key, self.stage, self.stage_at = act, 0, now()
            if self.rounds <= 1 and quiet >= q + 1:
                self.log(f"already quiet {quiet:.0f} min at start: treating the first nudge as sent")
                self.stage = 1
                return
        mins = int(quiet)
        if self.stage == 0:
            self.log(f"quiet {mins} min: nudging the Lead")
            self.send(NUDGE_LEAD.format(lead=self.mention(self.a.lead), mins=mins))
            self.stage, self.stage_at = 1, now()
        elif self.stage == 1 and now() - self.stage_at >= e * 60:
            self.log(f"quiet {mins} min: nudging every seat")
            everyone = " ".join(self.mention(s) for s in self.seats)
            self.send(NUDGE_ALL.format(all=everyone, mins=mins))
            self.stage, self.stage_at = 2, now()
        elif self.stage == 2 and now() - self.stage_at >= e * 60:
            self.log(f"quiet {mins} min: interrupting active turns so the nudge is delivered")
            self.interrupt_all(quiet)
            self.stage, self.stage_at = 3, now()
        elif self.stage == 3 and now() - self.stage_at >= e * 60:
            self.log(f"quiet {mins} min after interrupt: starting the cycle again")
            self.stall_key, self.stage = act, 0

    # ---- no-post mode: never writes to the room; only interrupts and restarts ----
    def last_commit(self):
        try:
            p = subprocess.run(creationflags=NOWIN, args=["git", "-C", str(self.repo), "log", "-1", "--format=%ct|%an|%s"],
                               capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
            if p.returncode == 0 and p.stdout.strip():
                ct, an, subj = p.stdout.strip().split("|", 2)
                return float(ct), an, subj
        except Exception:  # noqa: BLE001
            pass
        return 0.0, "", ""

    def seat_of(self, author: str, subject: str):
        def norm(x: str) -> str:
            return x.strip().lower().replace(" ", "-").replace("_", "-")
        base = {s.rstrip("0123456789").rstrip("-"): s for s in self.seats}
        base.update({s: s for s in self.seats})
        def strip(x: str) -> str:
            return x.rstrip("0123456789").rstrip("-")
        for cand in (norm(author), strip(norm(author))):
            if cand in base:
                return base[cand]
        head = norm(subject.split(":", 1)[0]) if ":" in subject else ""
        return base.get(head) or base.get(strip(head))

    def restart_seat(self, seat: str) -> None:
        data = self.status(seat)
        hs = self.room_session(data) if data else None
        if not hs or not hs.get("id"):
            self.log(f"{seat}: no room session to restart")
            return
        args = ["restart", "--as", self.handle(seat), "--host-session", str(hs["id"])]
        if self.a.dry_run:
            self.log(f"DRY restart {seat}: band {' '.join(args)}")
            return
        rc, out = self.run(args, timeout=120)
        self.restart_at = now()
        self.log(f"{seat}: restart rc={rc} {out.strip()[:200]}")

    def interrupt_seat(self, seat: str) -> None:
        data = self.status(seat)
        hs = self.room_session(data) if data else None
        args = ["runtime", "interrupt", "--as", self.handle(seat)]
        if hs and hs.get("id"):
            args += ["--host-session", str(hs["id"])]
        if self.a.dry_run:
            self.log(f"DRY interrupt {seat}: band {' '.join(args)}")
            return
        rc, out = self.run(args, timeout=60)
        self.log(f"{seat}: interrupt rc={rc} {out.strip()[:200]}")

    def check_stall_no_post(self) -> None:
        ct, author, subject = self.last_commit()
        if not ct:
            return
        commit_age = (now() - ct) / 60
        act = self.last_activity()
        quiet = (now() - act) / 60 if act else 0.0
        self.last_quiet = quiet
        if (self.repo / "RUN_REPORT.md").exists() and "RUN_REPORT" in subject.upper().replace(" ", "_"):
            return  # the run is closed; nothing to recover
        if self.np_key != ct:
            self.np_key, self.np_step, self.np_at, self.np_int_at = ct, 0, 0.0, 0.0
            self.np_failed = False
        live = [s for s in self.seats if str(self.seat_state.get(s, "")).endswith("/live")]
        # v11: the stall clock counts working time only. A pause in which no seat was active
        # (a provider limit, a finished hand-over) resets it, so seats that have just woken
        # are not interrupted for time they did not spend working.
        work_from = getattr(self, "work_from", None)
        if quiet >= 5:
            work_from = None
        elif work_from is None:
            work_from = now()
        self.work_from = work_from
        stall_age = (now() - max(ct, work_from)) / 60 if work_from else 0.0
        # v12: a silent room. Folder quiet and every seat idle for --silent-nudge minutes while the
        # run is not closed: one fixed nudge to the Lead as the Timekeeper seat, then one to every
        # seat after --escalate more minutes of the same quiet. Nothing else is ever posted.
        sn = self.a.silent_nudge
        if sn and not (self.repo / "RUN_REPORT.md").exists():
            seen = [self.seat_seen.get(s) for s in self.seats]
            idle_all = min((now() - t) / 60 for t in seen) if all(seen) else 0.0
            if getattr(self, "sn_key", None) != act:
                self.sn_key, self.sn_step, self.sn_at = act, 0, 0.0
            if quiet >= sn and idle_all >= sn:
                if self.sn_step == 0:
                    self.log(f"silent room: folder quiet {quiet:.0f} min, every seat idle {idle_all:.0f} min: nudging the Lead")
                    self.send(NUDGE_LEAD.format(lead=self.mention(self.a.lead), mins=int(quiet)))
                    self.sn_step, self.sn_at = 1, now()
                elif self.sn_step == 1 and now() - self.sn_at >= self.a.escalate * 60:
                    self.log(f"silent room: still quiet {quiet:.0f} min: nudging every seat")
                    everyone = " ".join(self.mention(s) for s in self.seats)
                    self.send(NUDGE_ALL.format(all=everyone, mins=int(quiet)))
                    self.sn_step, self.sn_at = 2, now()
                return
        # A) a turn that has run long with no commit: interrupt it, at most once per stall window
        grace = now() - self.restart_at < 15 * 60
        if live and not grace and stall_age >= self.a.commit_stall and now() - self.np_int_at >= self.a.commit_stall * 60:
            self.log(f"no commit for {stall_age:.0f} working min while {','.join(live)} in a turn: interrupting (no room post)")
            for s in live:
                self.interrupt_seat(s)
            self.np_int_at = now()
            return
        # B) nobody in a turn and the folder quiet: a report was probably lost; restart, never post
        if live or quiet < self.a.quiet:
            return
        e = self.a.escalate * 60
        if self.np_failed:
            return
        if self.np_step == 0 or now() - self.np_at >= e:
            if self.np_step >= 2:
                self.log(f"NO-POST RECOVERY FAILED: quiet {quiet:.0f} min after two restart rounds; "
                         f"restarts do not redeliver a turn that ended on its own or with an error. No further restarts for this stall.")
                if self.a.fallback_nudge:
                    everyone = " ".join(self.mention(s) for s in self.seats)
                    self.send(NUDGE_ALL.format(all=everyone, mins=int(quiet)))
                self.np_failed = True
                return
            self.log(f"quiet {quiet:.0f} min, no seat in a turn (round {self.np_step + 1} of 2): "
                     f"restarting every seat session (no room post)")
            for s in self.seats:
                self.restart_seat(s)
            self.np_step, self.np_at = self.np_step + 1, now()

    def round(self) -> None:
        self.rounds += 1
        self.check_seats()
        if self.a.post_nudges:
            self.check_quiet()
        else:
            self.check_stall_no_post()
        if self.rounds % 10 == 1:
            idle = ", ".join(f"{k} {((now() - v) / 60):.0f}m" for k, v in sorted(self.seat_seen.items()))
            states = ", ".join(f"{k} {v}" for k, v in sorted(self.seat_state.items()))
            self.log(f"alive: round {self.rounds}, folder quiet {self.last_quiet:.0f} min, stage {self.stage}; seat activity: {idle}; sessions: {states}")

    def main(self) -> int:
        self.log(f"watch start room={self.a.room} repo={self.repo} seats={self.seats} "
                 f"sender={self.a.sender} quiet={self.a.quiet} escalate={self.a.escalate} "
                 f"dry_run={self.a.dry_run} band={self.band}")
        while True:
            try:
                self.round()
            except Exception as e:  # noqa: BLE001
                self.log(f"round error: {type(e).__name__}: {e}")
            if self.a.once:
                return 0
            if (Path(self.log_path).parent / "STOP").exists():
                self.log("STOP file found: watch ends")
                return 0
            time.sleep(self.a.interval)


def parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--room", required=True, help="BAND chat id of the run's room")
    p.add_argument("--repo", required=True, help="shared working folder (root git repo)")
    p.add_argument("--owner", default="yaman.aydogan")
    p.add_argument("--seats", default="lead,spec-tester,builder,reviewer")
    p.add_argument("--lead", default="lead")
    p.add_argument("--sender", default="timekeeper", help="seat that signs the nudges")
    p.add_argument("--quiet", type=float, default=20, help="minutes of quiet before the first nudge")
    p.add_argument("--escalate", type=float, default=15, help="minutes between escalation steps")
    p.add_argument("--busy", type=float, default=10, help="a seat active within this many minutes is not interrupted")
    p.add_argument("--long-quiet", type=float, default=90, help="after this many quiet minutes even active seats are interrupted")
    p.add_argument("--interval", type=float, default=60, help="seconds between rounds")
    p.add_argument("--log", default="factory-watch.log")
    p.add_argument("--band", default="", help="path to band.exe (auto-detected)")
    p.add_argument("--post-nudges", action="store_true", help="old behaviour: post Timekeeper nudges into the room (default: never post)")
    p.add_argument("--fallback-nudge", action="store_true", help="rehearsal only: if restarts do not revive the room, post one nudge and log the failure")
    p.add_argument("--silent-nudge", type=float, default=0, help="no-post mode: minutes of folder quiet with every seat idle before one Timekeeper nudge to the Lead (0 = off)")
    p.add_argument("--commit-stall", type=float, default=40, help="no-post mode: minutes without a commit before a running turn is interrupted")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--once", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    import traceback
    args = parse()
    # one watch per log: a second copy exits quietly while the first holds the lock
    _lock = open(str(args.log) + ".lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(_lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(3)
    try:
        sys.exit(Watch(args).main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        with open(Path(args.log).with_suffix(".crash.txt"), "a", encoding="utf-8") as f:
            f.write(stamp() + "\n" + traceback.format_exc() + "\n")
        raise
