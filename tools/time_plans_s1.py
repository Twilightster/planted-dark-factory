"""Time POST /plans at the full data volume of spec §2 with 50 requests in flight.

    python tools/time_plans_s1.py [--src stage-1] [--rounds 6] [--limit 200]

Starts the service itself from source (`python -m app`, free port, fresh data folder, the
environment passed on, so PLAN_POLICY picks the policy), builds the fleet of
tests/stage-1/test_08_volume.py (300 deployments, 3,000 releases, 600 advisories, 54,000 open
exposures) and then plays rounds. Round r, day d = r + 2, sends 50 requests at once:
  6 x POST /plans {"day": d, "slots": 1000}   (one 201, five 409 already_planned)
  14 x GET /summary, 15 x GET /exposures?limit=500, 15 x POST scans of day d that change nothing
Before round 3 the 100 advisories A-<ppp>-5 are marked exploited, before round 4 the
advisories A-<ppp>-4, so the later plans see exploited and overdue exposures too.

Prints for each round the time of the plan that was made, the slowest POST /plans and the
slowest of the 50, and at the end the slowest POST /plans of all rounds. Spec §2: every
request within 1 s. Exit 0 under 1 s, 1 not, 2 the service or the build failed, 3 time limit.
Standard library only; the service is stopped by its own process handle.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tempfile
import threading
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
TESTS = REPO / "tests" / "stage-1"
sys.path.insert(0, str(TESTS))

import local                                                        # noqa: E402  (the runner)


def together(jobs):
    gate, out = threading.Barrier(len(jobs)), [None] * len(jobs)

    def run(at, job):
        gate.wait(timeout=20)
        start = time.monotonic()
        try:
            got = job()
        except Exception as error:                     # a refused or hung connection
            got = error
        out[at] = (got, time.monotonic() - start)

    threads = [threading.Thread(target=run, args=(at, job), daemon=True)
               for at, job in enumerate(jobs)]
    for one in threads:
        one.start()
    for one in threads:
        one.join(timeout=30)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=str(REPO / "stage-1"))
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--limit", type=float, default=200.0)
    args = parser.parse_args()
    deadline = time.monotonic() + args.limit

    work = tempfile.mkdtemp(prefix="c10-st-plans-")
    port = local.free_port()
    with open(os.path.join(work, "service.log"), "wb") as log:
        service = local.start(pathlib.Path(args.src), port, os.path.join(work, "data"), log)
        try:
            if not local.wait_healthy(port):
                print(f"no /health within 60 s; service log: {work}/service.log")
                return 2
            os.environ["BASE_URL"] = f"http://127.0.0.1:{port}"
            import api
            import test_08_volume as vol
            vol.Volume.setUpClass()
            if vol.Volume.built is not True:
                print(f"build failed: {vol.Volume.built}")
                return 2
            full = api.get("/summary", api.OPS)
            print(f"policy {os.environ.get('PLAN_POLICY', '(unset)')}; built: {full.json}; "
                  f"reset took {vol.Volume.reset_seconds:.2f} s")
            if full.json != vol.FULL:
                print(f"build is not the full volume, wanted {vol.FULL}")
                return 2

            worst_plan, worst_any, wrong = 0.0, 0.0, []
            for at in range(args.rounds):
                if time.monotonic() > deadline - 25:
                    print(f"TIME LIMIT of {args.limit} s near, stopped before round {at}")
                    return 3
                day = at + 2
                if at in (3, 4):
                    for p in range(vol.PACKAGES):
                        got = api.flag(f"A-{p:03d}-{8 - at}", day)
                        if got.status != 200:
                            wrong.append(f"round {at}: exploited A-{p:03d}-{8 - at} -> {got!r}")
                            break
                plans = [lambda: api.plan(day, 1000) for _ in range(6)]
                sums = [lambda: api.get("/summary", api.OPS) for _ in range(14)]
                pages = [lambda i=i: api.exposures(limit=500, after=f"{vol.dep(i)}/0")
                         for i in range(0, 150, 10)]
                scans = [lambda i=i: api.scan(vol.dep(i), day,
                                              {name: "1.0.0" for name in vol.packages_of(i)})
                         for i in range(15 * at, 15 * at + 15)]
                out = together(plans + sums + pages + scans)
                took = [one[1] if one else 30.0 for one in out]      # None: never came back
                statuses = [getattr(one[0], "status", repr(one[0])[:60]) if one else "none"
                            for one in out]
                made = [took[k] for k in range(6) if statuses[k] == 201]
                if sorted(map(str, statuses[:6])) != ["201"] + ["409"] * 5:
                    wrong.append(f"round {at}: plans answered {statuses[:6]}")
                if any(status != 200 for status in statuses[6:]):
                    wrong.append(f"round {at}: others answered {sorted(set(map(str, statuses[6:])))}")
                size = [len(one[0].json["plan"]["upgrades"]) for one in out[:6]
                        if one and getattr(one[0], "status", 0) == 201]
                worst_plan = max(worst_plan, max(took[:6]))
                worst_any = max(worst_any, max(took))
                print(f"round {at} day {day}: plan made in "
                      f"{made[0] if made else float('nan'):.3f} s with {size} upgrades; slowest "
                      f"POST /plans {max(took[:6]):.3f} s; slowest of 50 {max(took):.3f} s")
            after = api.get("/summary", api.OPS)
            print(f"afterwards: {after.json}")
            for line in wrong:
                print("WRONG:", line)
            print(f"slowest POST /plans over {args.rounds} rounds: {worst_plan:.3f} s; "
                  f"slowest of all requests: {worst_any:.3f} s; limit 1 s")
            return 0 if worst_plan < 1.0 and worst_any <= 1.0 and not wrong else 1
        finally:
            service.kill()
            service.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(main())
