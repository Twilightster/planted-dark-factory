"""Is every plan of a world_3 quarter lawful? Plays one quarter of the job's simulator
(test/world_3.py, imported read-only) against a service and checks each plan the service gives
with the stage-3 reference model's judge: rules 3 and 4 of §1 as spec/stage-3.md "Plans" writes
them, and every earlier plan rule (window, freeze, a package the deployment runs, a released and
newer version, no yanked release, one upgrade per deployment and package, slots as stage 2
counts them, day and slots as asked).

    python tools/judge_w3.py --src stage-3 --profile standard|shared|staggered --seed N
        [--policy unset|baseline|<other>]   PLAN_POLICY of the service it starts (unset: its default)
        [--url http://127.0.0.1:PORT]       a running service instead of --src
        [--deployments 200 --packages 60 --advisories 400 --days 90]   the quarter's size
        [--cross]      also compare the quick search of sets with the model's try-every-one
                       search on every plan (small quarters only)
        [--limit 240]  seconds; the run stops by itself and says how far it came
        [--plans FILE] every plan as answered (day, slots, upgrades), one JSON line each, so
                       two runs of one quarter can be compared

The model (tools/model_s3.py, written from the job text alone) is sent every POST the world
sends, so it holds the fleet the service was told; a POST the two answer with a different status
is printed, since the model then no longer stands for the service. The judge's rule 4 needs to
know whether a set of upgrades of one deployment exists that rule 3 allows to be added and that
closes an open exposure. The model tries every set, which a full quarter is too large for; here
`Quick.sets_for` answers the same question exactly: a requirement left broken can only be mended
by moving the required package into its range or the requiring package to a newer release, so
only those moves are tried, each package once. --cross checks the two agree.

Prints one line per breach with the day, slots and reason, then the counts. Never reads or
imports product code. Standard library only. Exit 0 no breach, 1 a breach or the model and the
service parted or the world stopped the quarter, 3 time limit.
"""
from __future__ import annotations

import argparse
import http.client
import json
import pathlib
import sys
import time
import types
import urllib.parse

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import drive_s1  # noqa: E402
import model_s2  # noqa: E402
import model_s3  # noqa: E402
from model_s2 import inside  # noqa: E402

WORLD = REPO.parent.parent / "starfield-buildathon-2026" / "challenges" / "exposure" / "test"
NODES = 200000                           # a search of sets larger than this is counted, not judged


class TimeUp(Exception):
    pass


class Quick(model_s3.Model):
    """The stage-3 model without the copies it keeps for `as_of`, and with an exact search for
    one set of upgrades instead of every set with the fewest upgrades."""
    cut = 0

    def route(self, method, target, token, key, raw):
        return model_s2.Model.route(self, method, target, token, key, raw)

    def first_broken(self, deployment_id, moved):
        """As Model.broken, but names the requirement: (requiring package, required package, range)."""
        runs = dict(self.deployments[deployment_id]["packages"])
        runs.update(moved)
        for package, text in runs.items():
            for need in self.needs(package, text):
                other = (package[0], need["package"])
                if package in moved or other in moved:
                    version = runs.get(other)
                    if version is None or not inside(package[0], version, [need["range"]]):
                        return package, other, need["range"]
        return None

    def sets_for(self, pair, upgrades, slots):
        """[one set] of upgrades of the pair's deployment that rule 3 allows to be added to the
        plan together and that closes the pair, or []."""
        deployment_id, package = pair[0], self.package_of(pair[1])
        planned = self.moves(deployment_id, upgrades)
        if package in planned:
            return []
        runs = self.deployments[deployment_id]["packages"]
        seen, nodes = set(), [0]

        def search(chosen):
            mark = frozenset(chosen.items())
            if mark in seen:
                return None
            seen.add(mark)
            nodes[0] += 1
            if nodes[0] > NODES:
                raise OverflowError
            extra = [{"deployment_id": deployment_id, "ecosystem": one[0], "package": one[1], "version": text}
                     for one, text in chosen.items()]
            if self.slots_of(upgrades + extra) > slots:
                return None                              # slots only grow as a set does
            moved = {**planned, **chosen}
            problem = self.first_broken(deployment_id, moved)
            if problem is None:
                return extra
            holder, wanted, span = problem
            options = []
            if wanted in runs and wanted not in moved:
                options += [(wanted, text) for text in self.newer(deployment_id, wanted)
                            if inside(wanted[0], text, [span])]
            if holder not in moved:
                options += [(holder, text) for text in self.newer(deployment_id, holder)]
            for one, text in options:
                found = search({**chosen, one: text})
                if found:
                    return found
            return None

        try:
            for text in self.closing(pair):
                found = search({package: text})
                if found:
                    return [found]
        except OverflowError:
            Quick.cut += 1
        return []


class Tap:
    """What world_1.World asks of a service, over http.client, with every POST also sent to the
    model and every plan judged on the model's state."""

    def __init__(self, url, model, deadline, cross):
        split = urllib.parse.urlsplit(url)
        self.where, self.model, self.deadline, self.cross = (split.hostname, split.port or 80), model, deadline, cross
        self.conn = None
        self.calls, self.slowest = 0, 0.0
        self.plans = self.upgrades = self.below = self.breaches = self.parted = 0
        self.cross_asked = self.cross_differ = 0
        self.lines = []
        self.given = []                                  # every plan as it was answered, for --plans

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def reconnect(self):
        self.close()

    def ask(self, method, target, token, key, raw):
        if time.monotonic() > self.deadline:
            raise TimeUp
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if key is not None:
            headers["Idempotency-Key"] = key
        if raw is not None:
            headers["Content-Type"] = "application/json"
        started = time.monotonic()
        for attempt in (1, 2):                           # a kept connection the service closed: once more
            try:
                if self.conn is None:
                    self.conn = http.client.HTTPConnection(*self.where, timeout=10)
                self.conn.request(method, target, body=raw, headers=headers)
                got = self.conn.getresponse()
                status, body = got.status, got.read()
                break
            except (OSError, http.client.HTTPException) as error:
                self.close()
                if attempt == 2:
                    raise self.world_error(f"{method} {target}: no answer: {error!r}") from None
        self.calls += 1
        self.slowest = max(self.slowest, time.monotonic() - started)
        return status, body

    world_error = RuntimeError                           # replaced by world_1.WorldError in main()

    def reset(self, body):
        raw = json.dumps(body).encode()
        status, answer = self.ask("POST", "/_test/reset", None, None, raw)
        if status != 204:
            raise self.world_error(f"reset answered {status}: {answer[:200]!r}")
        self.model.handle("POST", "/_test/reset", None, None, raw)

    def get(self, path, token, **params):
        target = path + ("?" + urllib.parse.urlencode(params) if params else "")
        status, answer = self.ask("GET", target, token, None, None)
        if status != 200:
            raise self.world_error(f"GET {path} answered {status}: {answer[:200]!r}")
        return json.loads(answer)

    def post(self, path, token, body, key):
        raw = json.dumps(body).encode()
        status, answer = self.ask("POST", path, token, key, raw)
        try:
            answer = json.loads(answer)
        except ValueError:
            raise self.world_error(f"POST {path} answered {status} without JSON: {answer[:200]!r}") from None
        if path == "/plans":
            if status == 201:
                plan = answer.get("plan") if isinstance(answer, dict) else None
                self.given.append({"day": body["day"], "slots": body["slots"],
                                   "upgrades": plan.get("upgrades") if isinstance(plan, dict) else None})
                self.judge(body, answer)
                self.model.day = max(self.model.day, body["day"])
            return status, answer
        mine = self.model.handle("POST", path, token, key, raw)[0]
        if mine != status:
            self.parted += 1
            self.lines.append(f"PARTED day {body.get('day')}: POST {path} answered {status}, the model {mine}: "
                              f"{json.dumps(body)[:200]}")
        return status, answer

    def judge(self, asked, answer):
        day, slots = asked["day"], asked["slots"]
        self.plans += 1
        wrong = self.model.judge(answer, day, slots)
        plan = answer.get("plan") if isinstance(answer, dict) else None
        upgrades = plan.get("upgrades") if isinstance(plan, dict) else None
        if isinstance(upgrades, list):
            self.upgrades += len(upgrades)
            try:
                self.below += self.model.slots_of(upgrades) < slots
            except (KeyError, TypeError):
                pass                                     # a misshapen upgrade: the judge has said so
        if wrong:
            self.breaches += 1
            for line in wrong[:3]:
                self.lines.append(f"BREACH day {day} slots {slots}: {line[:400]}")
        elif self.cross:
            self.compare(upgrades, day, slots)

    def compare(self, upgrades, day, slots):
        """--cross: the quick search and the model's own, on every exposure a plan could reach."""
        model = self.model
        for more in (slots, slots + 2):
            for pair in sorted(model.exposures):
                if day % 7 in model.deployments[pair[0]]["windows"] and not model.frozen(pair[0], day):
                    quick = model.sets_for(pair, upgrades, more)
                    slow = model_s3.Model.sets_for(model, pair, upgrades, more)
                    self.cross_asked += 1
                    if bool(quick) != bool(slow) or (quick and not model.fits(upgrades, quick[0], more)):
                        self.cross_differ += 1
                        self.lines.append(f"CROSS day {day} slots {more} {pair}: quick {quick[:1]}, "
                                          f"every-one {slow[:1]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=None)
    parser.add_argument("--url", default=None)
    parser.add_argument("--module", default="app")
    parser.add_argument("--policy", default="unset")
    parser.add_argument("--profile", choices=("standard", "shared", "staggered"), default="standard")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--deployments", type=int, default=200)
    parser.add_argument("--packages", type=int, default=60)
    parser.add_argument("--advisories", type=int, default=400)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--cross", action="store_true")
    parser.add_argument("--world", default=str(WORLD), help="the folder of the job's world_3.py")
    parser.add_argument("--limit", type=float, default=240.0)
    parser.add_argument("--plans", default=None, help="write every plan's day, slots and upgrades here")
    args = parser.parse_args()
    if (args.src is None) == (args.url is None):
        raise SystemExit("give --src or --url")
    deadline = time.monotonic() + args.limit

    try:
        import httpx  # noqa: F401  pylint: disable=unused-import,import-outside-toplevel
    except ImportError:                                  # world_1 names it only inside its own Http client
        sys.modules["httpx"] = types.ModuleType("httpx")
    sys.path.insert(0, args.world)
    import world_3  # pylint: disable=import-outside-toplevel,import-error

    Tap.world_error = world_3.WorldError
    owned = drive_s1.Owned(args.src, args.policy, args.module) if args.src else None
    tap = Tap(owned.url if owned else args.url, Quick(), deadline, args.cross)
    stopped, day, code = "", 0, 0
    try:
        quarter = world_3.make_quarter(args.seed, deployments=args.deployments, packages=args.packages,
                                       advisories=args.advisories, days=args.days, profile=args.profile)
        world = world_3.World(quarter, tap)
        try:
            while not world.finished():
                world.step()
        finally:
            day = world.day
    except TimeUp:
        stopped, code = f"stopped by the time limit of {args.limit:g} s", 3
    except world_3.WorldError as error:
        stopped, code = f"the world stopped the quarter: {str(error)[:400]}", 1
    finally:
        tap.close()
        if owned:
            owned.kill()
    if args.plans:
        pathlib.Path(args.plans).write_text(
            "".join(json.dumps(one, sort_keys=True) + chr(10) for one in tap.given), "utf-8")
    for line in tap.lines:
        print(line)
    print(f"{args.profile} seed {args.seed}, policy {args.policy}: {day} of {args.days} days played"
          + (f", {stopped}" if stopped else "")
          + f"; plans checked {tap.plans}, upgrades in them {tap.upgrades}, plans below their slots "
          f"(rule 4 searched) {tap.below}, breaches {tap.breaches}, searches cut off {Quick.cut}, "
          f"POSTs where model and service parted {tap.parted}"
          + (f", cross checks {tap.cross_asked} with {tap.cross_differ} different" if args.cross else "")
          + f"; {tap.calls} requests, slowest {tap.slowest:.3f} s")
    if tap.breaches or tap.parted or tap.cross_differ:
        code = code or 1
    return code


if __name__ == "__main__":
    sys.exit(main())
