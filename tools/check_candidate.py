"""One check of a candidate way to plan, for stage 3's improvement step.

    python tools/check_candidate.py --src <stage-3 folder> [--policy unset|baseline|<other>] [--seeds 1-3]
        [--parts tests,judge,loss]  which parts to run (default all three)
        [--jobs 14]                 how many runs side by side
        [--limit 270]               seconds for the whole check; what still runs then is stopped
        [--python <exe>]            the Python that has httpx, for tools/loss.py
                                    (default: the kickoff package's .venv)
        [--keep <folder>]           where the outputs go (default: a new temp folder)

--src is the folder that holds the candidate's `app` (a snapshot's stage-3, or stage-3 itself);
--policy is the PLAN_POLICY the candidate runs under (unset: the service's own default).

It runs the candidate through
 1. tests/stage-3 (tests/stage-3/local.py) under the given policy and under PLAN_POLICY=baseline;
 2b. the same judge on twelve small quarters (8 deployments at seeds 1-3 with --cross, 20
    deployments at seed 1, each profile): there nearly every plan takes fewer than its slots,
    so rule 4 is searched on every plan; a full quarter searches it on a handful.
 2. tools/judge_w3.py on the three profiles at seed 1 under the given policy: every plan of a
    world_3 quarter judged by the stage-3 reference model (rules 3 and 4 and the earlier ones);
 3. tools/loss.py --world 3 on the three profiles over the seeds under the given policy, with
    the total against the figures measured on bc604da (commit bc92c2b, NOTES-spec-tester.md):
    the starting policy (PLAN_POLICY=baseline) and that commit's default policy.

and prints one screen: PASS or FAIL per part, then the loss table. A part passes when
 1. both test runs end with exit 0;
 2. every quarter is played to its last day with no breach and no POST on which model and
    service parted;
 3. no quarter broke and the total loss is not above the starting policy's on the same quarters.

Every run starts its own service on a free port with a fresh data folder and stops it. Never
reads or imports product code. Standard library only. Exit 0 all parts pass, 1 a part failed,
3 the time limit stopped a run.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
KICKOFF = pathlib.Path(os.environ.get("KICKOFF", r"C:\Users\HP\Desktop\df26\starfield-buildathon-2026"))
PROFILES = ("standard", "shared", "staggered")

# world_3 loss at the default size on bc604da (bc92c2b): (profile, seed) -> (baseline, default)
MEASURED = {
    ("standard", 1): (226395759, 212667055), ("standard", 2): (188795925, 171240008),
    ("standard", 3): (152185874, 115664833),
    ("shared", 1): (323625810, 319962842), ("shared", 2): (317930990, 294664776),
    ("shared", 3): (249145729, 201335799),
    ("staggered", 1): (316092810, 314823662), ("staggered", 2): (302201889, 288628747),
    ("staggered", 3): (229803563, 198316958),
}


def seeds_of(text):
    """'1,2,5-7' -> [1, 2, 5, 6, 7]."""
    out = []
    for part in text.split(","):
        low, _, high = part.strip().partition("-")
        out.extend(range(int(low), int(high or low) + 1))
    return out


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def stop_tree(process):
    """Stop a run this check started, and the service that run started, by its process number."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        process.kill()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def run(job, deadline):
    """Run one job with its output in a file; returns (job, exit code or None when stopped)."""
    env = dict(os.environ)
    env.pop("PLAN_POLICY", None)
    if job["policy"] != "unset":
        env["PLAN_POLICY"] = job["policy"]
    started = time.monotonic()
    with open(job["out"], "wb") as sink:
        process = subprocess.Popen(job["argv"], cwd=str(REPO), env=env, stdout=sink,  # pylint: disable=consider-using-with
                                   stderr=subprocess.STDOUT)
        try:
            code = process.wait(timeout=max(1.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            stop_tree(process)
            code = None
    job["seconds"] = time.monotonic() - started
    return job, code


def text_of(path):
    try:
        return pathlib.Path(path).read_text("utf-8", "replace")
    except OSError:
        return ""


def tests_line(job, code):
    text = text_of(job["out"])
    ran = re.search(r"Ran (\d+) tests", text)
    failed = re.findall(r"^(?:FAIL|ERROR): (\S+)", text, re.M)
    if code is None or code == 3:
        return False, f"{job['policy']}: stopped by the time limit"
    if code == 2:
        return False, f"{job['policy']}: the service gave no /health"
    line = f"{job['policy']}: {ran.group(1) if ran else '?'} run, " + (
        "all pass" if code == 0 else f"exit {code}, {len(failed)} fail ({', '.join(failed[:3])})")
    return code == 0, line


SMALL = {"tiny": ["--deployments", "8", "--packages", "10", "--advisories", "40", "--days", "30", "--cross"],
         "small": ["--deployments", "20", "--packages", "20", "--advisories", "80", "--days", "45"]}


def judge_line(job, code):
    text = text_of(job["out"])
    found = re.search(r"(\d+) of (\d+) days played.*?plans checked (\d+).*?\(rule 4 searched\) (\d+), "
                      r"breaches (\d+).*?parted (\d+)", text)
    if code is None or not found:
        return False, f"{job['profile']}: " + ("stopped by the time limit" if code is None
                                               else f"exit {code}, no summary line")
    days, of, plans, below, breaches, parted = (int(n) for n in found.groups())
    line = f"{job['profile']}: {days} of {of} days, {plans} plans ({below} below their slots), {breaches} breaches"
    if parted:
        line += f", {parted} POSTs parted"
    return code == 0 and days == of, line


def main():  # pylint: disable=too-many-locals,too-many-branches,too-many-statements
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True)
    parser.add_argument("--policy", default="unset")
    parser.add_argument("--seeds", default="1-3")
    parser.add_argument("--parts", default="tests,judge,loss")
    parser.add_argument("--jobs", type=int, default=14)
    parser.add_argument("--limit", type=float, default=270.0)
    parser.add_argument("--python", default=None)
    parser.add_argument("--keep", default=None)
    args = parser.parse_args()
    src = pathlib.Path(args.src).resolve()
    if not (src / "app").exists():
        raise SystemExit(f"{src} holds no app: give the candidate's stage-3 folder")
    parts = [part.strip() for part in args.parts.split(",") if part.strip()]
    if not parts or set(parts) - {"tests", "judge", "loss"}:
        raise SystemExit("--parts: tests, judge, loss")
    seeds = seeds_of(args.seeds)
    keep = pathlib.Path(args.keep or tempfile.mkdtemp(prefix="check-candidate-")).resolve()
    keep.mkdir(parents=True, exist_ok=True)
    python = args.python or str(KICKOFF / ".venv" / "Scripts" / "python.exe")
    if "loss" in parts and not pathlib.Path(python).exists():
        raise SystemExit(f"no Python at {python}: give --python, the one that has httpx")

    jobs = []
    if "loss" in parts:
        for profile in PROFILES:
            for seed in seeds:
                name = f"loss-{profile}-{seed}"
                jobs.append({"part": "loss", "policy": args.policy, "profile": profile, "seed": seed,
                             "out": str(keep / f"{name}.txt"), "json": str(keep / f"{name}.json"),
                             "argv": [python, "tools/loss.py", "--world", "3", "--profile", profile,
                                      "--seeds", str(seed), "--start",
                                      ("python" if " " in sys.executable else sys.executable) + " -m app",
                                      "--cwd", str(src), "--port", str(free_port()),
                                      "--json", str(keep / f"{name}.json")]})
    if "judge" in parts:
        for profile in PROFILES:
            jobs.append({"part": "judge", "policy": args.policy, "profile": profile,
                         "out": str(keep / f"judge-{profile}.txt"),
                         "argv": [sys.executable, "tools/judge_w3.py", "--src", str(src), "--profile", profile,
                                  "--seed", "1", "--policy", args.policy,
                                  "--limit", str(max(10, int(args.limit - 20)))]})
    if "judge" in parts:                     # small quarters: nearly every plan is below its slots
        for profile in PROFILES:
            for label, seed, size in [("tiny", seed, SMALL["tiny"]) for seed in (1, 2, 3)] + [("small", 1, SMALL["small"])]:
                jobs.append({"part": "small", "policy": args.policy, "profile": f"{label} {profile} seed {seed}",
                             "out": str(keep / f"judge-{label}-{profile}-{seed}.txt"),
                             "argv": [sys.executable, "tools/judge_w3.py", "--src", str(src), "--profile", profile,
                                      "--seed", str(seed), "--policy", args.policy,
                                      "--limit", str(max(10, int(args.limit - 20)))] + size})
    if "tests" in parts:
        for policy in dict.fromkeys((args.policy, "baseline")):
            jobs.append({"part": "tests", "policy": policy, "out": str(keep / f"tests-{policy}.txt"),
                         "argv": [sys.executable, "tests/stage-3/local.py", "--src", str(src),
                                  "--limit", str(max(10, int(args.limit - 20))),
                                  "--out", str(keep / f"tests-{policy}-full.txt")]})

    started = time.monotonic()
    deadline = started + args.limit
    with concurrent.futures.ThreadPoolExecutor(max(1, args.jobs)) as pool:
        done = list(pool.map(lambda job: run(job, deadline), jobs))
    timed_out = any(code is None for _, code in done)

    print(f"check_candidate: {src}, policy {args.policy}, seeds {args.seeds}; "
          f"{len(jobs)} runs in {time.monotonic() - started:.0f} s; outputs in {keep}")
    verdicts = []
    if "tests" in parts:
        lines = [tests_line(job, code) for job, code in done if job["part"] == "tests"]
        verdicts.append(all(ok for ok, _ in lines))
        print(f"1 tests/stage-3       {'PASS' if verdicts[-1] else 'FAIL'}   " + "; ".join(text for _, text in lines))
    if "judge" in parts:
        lines = [judge_line(job, code) for job, code in done if job["part"] == "judge"]
        verdicts.append(all(ok for ok, _ in lines))
        print(f"2 judge_w3, seed 1    {'PASS' if verdicts[-1] else 'FAIL'}   " + "; ".join(text for _, text in lines))
        for job, code in done:
            if job["part"] == "judge" and code != 0:
                for line in text_of(job["out"]).splitlines()[:3]:
                    print(f"     {job['profile']}: {line[:200]}")
        lines = [judge_line(job, code) for job, code in done if job["part"] == "small"]
        verdicts.append(all(ok for ok, _ in lines))
        counts = [re.search(r"(\d+) plans \((\d+) below", text) for _, text in lines]
        print(f"2b judge_w3, small    {'PASS' if verdicts[-1] else 'FAIL'}   {len(lines)} small quarters "
              f"(8 and 20 deployments, the 8s with --cross): {sum(int(c.group(1)) for c in counts if c)} plans, "
              f"{sum(int(c.group(2)) for c in counts if c)} below their slots, "
              f"{sum(not ok for ok, _ in lines)} quarters with a breach or not played out")
        for ok, line in lines:
            if not ok:
                print(f"     {line[:200]}")
        for job, code in done:
            if job["part"] == "small" and code != 0:
                for line in text_of(job["out"]).splitlines()[:2]:
                    print(f"     {job['profile']}: {line[:200]}")
    if "loss" in parts:
        rows, broke, slowest = [], [], 0.0
        for job, code in done:
            if job["part"] != "loss":
                continue
            try:
                entry = json.loads(text_of(job["json"]))[0]
            except (ValueError, IndexError):
                entry = {"loss": None, "broke": "stopped by the time limit" if code is None
                         else f"exit {code}, no result: {text_of(job['out']).strip().splitlines()[-1:]}"}
            slowest = max(slowest, entry.get("slowest_s") or 0.0)
            if entry["loss"] is None:
                broke.append(f"{job['profile']} seed {job['seed']}: BROKE day {entry.get('day')}: "
                             f"{str(entry.get('broke'))[:200]}")
            rows.append((job["profile"], job["seed"], entry["loss"]))
        known = [(profile, seed, loss) for profile, seed, loss in rows
                 if loss is not None and (profile, seed) in MEASURED]
        total = sum(loss for _, _, loss in known)
        base = sum(MEASURED[(profile, seed)][0] for profile, seed, _ in known)
        first = sum(MEASURED[(profile, seed)][1] for profile, seed, _ in known)
        verdicts.append(not broke and bool(known) and total <= base)
        print(f"3 loss, world 3       {'PASS' if verdicts[-1] else 'FAIL'}   " + (
            f"total {total} = {total / base:.4f} of the starting policy's {base}; "
            f"{total / first:.4f} of bc604da's default {first}" if known else "no quarter with a measured figure")
              + f"; {len(broke)} broke; slowest answer {slowest:.3f} s")
        for line in broke:
            print(f"     {line}")
        print("     profile    seed       loss   starting policy   ratio   bc604da default   ratio")
        for profile, seed, loss in rows:
            if loss is None:
                print(f"     {profile:9s} {seed:5d}      BROKE")
            elif (profile, seed) in MEASURED:
                start, default = MEASURED[(profile, seed)]
                print(f"     {profile:9s} {seed:5d} {loss:10d}   {start:15d}  {loss / start:.4f}   "
                      f"{default:15d}  {loss / default:.4f}")
            else:
                print(f"     {profile:9s} {seed:5d} {loss:10d}   no measured figure for this seed")
        for profile in PROFILES:
            mine = [(seed, loss) for name, seed, loss in known if name == profile]
            if len(mine) > 1:
                start = sum(MEASURED[(profile, seed)][0] for seed, _ in mine)
                default = sum(MEASURED[(profile, seed)][1] for seed, _ in mine)
                loss = sum(loss for _, loss in mine)
                print(f"     {profile:9s}   all {loss:10d}   {start:15d}  {loss / start:.4f}   "
                      f"{default:15d}  {loss / default:.4f}")
    code = 3 if timed_out else 0 if all(verdicts) else 1
    print(f"RESULT: {'PASS' if code == 0 else 'FAIL'} (exit {code})"
          + (" - a run was stopped by the time limit" if timed_out else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())
