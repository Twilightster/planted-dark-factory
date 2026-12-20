"""The team check for stage 1: one command, one short summary.

    python tools/check_s1.py [--src stage-1] [--out summary.txt]

Runs, against the stage folder given by --src (the service is started from source by each
part itself: `python -m app`, a free port, a fresh data folder):

  1. tests/stage-1 with PLAN_POLICY unset           (tests/stage-1/local.py)
  2. tests/stage-1 with PLAN_POLICY=baseline
  3. the model driver, policy unset: every plan checked against rules 3 and 4 of section 1
     (tools/drive_s1.py --policy unset --seed 400 --sequences 8)
  4. the model driver, policy baseline: every plan compared with the plan of section 14
     (tools/drive_s1.py --policy baseline --seed 500 --sequences 8)
  5. POST /plans timed at the full volume of section 2 with 50 requests in flight
     (tools/time_plans_s1.py --rounds 6), reporting the slowest POST /plans

Parts 1 and 4 run side by side, then parts 2 and 3, then part 5 alone: a driver is done long
before the suite reaches its volume tests, and the timing part gets the machine to itself.
Every part has its own time limit, handed to the tool and enforced here a little later; the
whole run ends within 290 s, a part that no longer fits is not started and counts as failed.

The summary (printed, and written to --out) has one PASS or FAIL line per part and a RESULT
line. Exit 0 all pass, 1 a part failed, 3 a part hit its time limit or was not started.
Standard library only. Only processes started here are stopped, by their process number.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
RUNNER = REPO / "tests" / "stage-1" / "local.py"
DRIVER = REPO / "tools" / "drive_s1.py"
TIMER = REPO / "tools" / "time_plans_s1.py"
WHOLE = 290.0           # seconds for the whole run
SEEDS = {"unset": 400, "baseline": 500}


class Part:
    """One tool run: argv(inner limit) builds the command, read(part) gives (ok, text, notes)."""

    def __init__(self, name, argv, read, env, log, outer, slack, least):
        self.name, self.argv, self.read, self.env, self.log = name, argv, read, env, log
        self.outer, self.slack, self.least = outer, slack, least
        self.proc = self.sink = self.code = None
        self.state, self.seconds, self.limit = "not started", 0.0, 0.0

    def start(self, left: float) -> None:
        self.limit = min(self.outer, left - 3)
        if self.limit < self.least:
            self.state = "no time"
            return
        self.sink = open(self.log, "wb")
        own = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
        self.began = time.monotonic()
        self.proc = subprocess.Popen(self.argv(self.limit - self.slack), env=self.env,
                                     cwd=str(REPO), stdout=self.sink,
                                     stderr=subprocess.STDOUT, **own)
        self.state = "running"

    def poll(self) -> bool:
        """True while still running; stops the part once it is over its limit."""
        if self.state != "running":
            return False
        code = self.proc.poll()
        over = time.monotonic() - self.began > self.limit
        if code is None and not over:
            return True
        if code is None:
            stop(self.proc)
            self.state = "time limit"
        else:
            self.code, self.state = code, "done"
        self.seconds = time.monotonic() - self.began
        self.sink.close()
        return False

    def lines(self, path=None) -> list:
        try:
            return pathlib.Path(path or self.log).read_text("utf-8", "replace").splitlines()
        except OSError:
            return []

    def report(self) -> tuple:
        if self.state == "no time":
            return False, "not started: the whole run's time limit is too near", []
        if self.state == "time limit":
            return False, f"TIME LIMIT of {self.limit:.0f} s reached, stopped", self.lines()[-3:]
        return self.read(self)


def stop(proc: subprocess.Popen) -> None:
    """Stop one process started here, with what it started, by its process number."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def read_tests(raw):
    def read(part):
        lines = part.lines(raw)
        ran = [re.match(r"Ran (\d+) tests? in ([\d.]+)s", line) for line in lines]
        ran = [m for m in ran if m]
        verdict = [line for line in lines if line.startswith(("OK", "FAILED"))]
        heads = [line for line in lines if line.startswith(("FAIL:", "ERROR:"))]
        if not ran or not verdict:
            return False, f"no test result, exit {part.code}", (lines or part.lines())[-3:]
        count = int(ran[-1].group(1))
        ok = part.code == 0 and count > 0 and verdict[-1].startswith("OK")
        return ok, f"{count} tests, {verdict[-1]}", [] if ok else heads[:12]
    return read


def read_driver(part):
    lines = part.lines()
    last = [re.match(r"(\d+) of (\d+) sequences from seed .*?(\d+) with a difference", line)
            for line in lines]
    last = [m for m in last if m]
    if not last:
        return False, f"no driver result, exit {part.code}", lines[-3:]
    done, want, differ = (int(last[-1].group(k)) for k in (1, 2, 3))
    ok = part.code == 0 and done == want and differ == 0
    notes = [line[:200] for line in lines if line.startswith("DIFFERENCE")][:5]
    return ok, last[-1].string, [] if ok else notes


def read_timer(part):
    lines = part.lines()
    last = [line for line in lines if line.startswith("slowest POST /plans over")]
    if not last:
        return False, f"no timing result, exit {part.code}", lines[-3:]
    notes = [line[:200] for line in lines if line.startswith(("WRONG:", "TIME LIMIT"))][:5]
    return part.code == 0, last[-1], [] if part.code == 0 else notes


def git(src: pathlib.Path, *words: str) -> str:
    try:
        done = subprocess.run(["git", "-C", str(src), *words], capture_output=True, text=True,
                              timeout=10)
        return done.stdout.strip() if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def where(src: pathlib.Path) -> str:
    head = git(src, "rev-parse", "--short", "HEAD")
    if not head:
        return f"{src} (not in a git repository)"
    last = git(src, "log", "-1", "--format=%h", "--", ".")
    dirty = git(src, "status", "--porcelain", "--", ".")
    return (f"{src} at commit {head}, stage folder last changed in {last or '?'}, "
            + ("with uncommitted changes in the folder" if dirty else "folder clean"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=str(REPO / "stage-1"))
    parser.add_argument("--out", default=None)
    parser.add_argument("--sequences", type=int, default=8)
    args = parser.parse_args()
    began = time.monotonic()
    deadline = began + WHOLE
    src = pathlib.Path(args.src).resolve()
    if not (src / "app").is_dir():
        print(f"no app folder in {src}")
        return 2
    work = pathlib.Path(tempfile.mkdtemp(prefix="c10-check-"))

    plain = {key: value for key, value in os.environ.items()
             if key not in ("PLAN_POLICY", "SERVICE_MODULE", "BASE_URL", "SERVICE_SRC")}
    python = sys.executable

    def tests(label, env):
        raw = work / f"tests-{label}-raw.txt"
        return Part(f"tests, PLAN_POLICY {'unset' if label == 'unset' else '=' + label}",
                    lambda limit: [python, str(RUNNER), "--src", str(src), "--out", str(raw),
                                   "--limit", f"{limit:.0f}"],
                    read_tests(raw), env, work / f"tests-{label}.txt", 118, 10, 60)

    def driver(policy, what):
        return Part(f"driver, policy {policy}, {what}",
                    lambda limit: [python, str(DRIVER), "--src", str(src), "--policy", policy,
                                   "--seed", str(SEEDS[policy]), "--sequences",
                                   str(args.sequences), "--limit", f"{limit:.0f}"],
                    read_driver, plain, work / f"driver-{policy}.txt", 100, 12, 40)

    timer = Part("plan timing, full volume, 50 in flight",
                 lambda limit: [python, str(TIMER), "--src", str(src), "--rounds", "6",
                                "--limit", f"{limit:.0f}"],
                 read_timer, plain, work / "timing.txt", 120, 8, 60)
    phases = [
        [tests("unset", plain), driver("baseline", "plans against section 14")],
        [tests("baseline", dict(plain, PLAN_POLICY="baseline")),
         driver("unset", "plans against rules 3 and 4")],
        [timer],
    ]
    for phase in phases:
        for part in phase:
            part.start(deadline - time.monotonic())
        while any([part.poll() for part in phase]):
            time.sleep(0.2)

    order = [phases[0][0], phases[1][0], phases[1][1], phases[0][1], timer]
    out, good, late = [f"team check, stage 1: {where(src)}"], True, False
    for part in order:
        ok, text, notes = part.report()
        good, late = good and ok, late or part.state != "done"
        out.append(f"{'PASS' if ok else 'FAIL'}  {part.name}: {text}  [{part.seconds:.0f} s]")
        out.extend(f"      {note}" for note in notes)
    total = time.monotonic() - began
    out.append(f"RESULT: {'PASS' if good else 'FAIL'} in {total:.0f} s (limit 300 s); "
               f"raw output in {work}")
    text = "\n".join(out) + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text, "utf-8")
    sys.stdout.buffer.write(text.encode(sys.stdout.encoding or "utf-8", "replace"))
    return 0 if good else 3 if late else 1


if __name__ == "__main__":
    sys.exit(main())
