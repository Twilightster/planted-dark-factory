"""Play seeded random sequences of calls against the stage-2 reference model
(tools/model_s2.py) and a running stage-2 Exposure service, and print every difference with
its seed, its step and a short sequence of calls that shows it.

    python tools/drive_s2.py --src stage-2 --seed 1 --sequences 20
        starts the service itself from source (`python -m app` in --src) on a free port with a
        fresh data folder and PLAN_POLICY=<--policy>, restarts it in the middle of sequences
        (a hard kill) and stops it by its own process handle at the end.
    python tools/drive_s2.py --url http://127.0.0.1:<port> --seed 1 --sequences 20
    ... --src1 stage-1
        also starts the stage-1 service (PLAN_POLICY=baseline); every fourth sequence then
        begins with stage-1 calls played against it and the stage-1 model, its export is
        imported into the stage-2 service, and the sequence goes on from that state
        (stage 2, "Upgrades": every package in plain, earlier answers repeated as they were).

  --policy baseline   (default) every plan must equal the model's plan under "A starting
                      policy" of stage 2 (upgrades as a set)
  --policy <other>    every plan is checked against rules 3 and 4 as stage 2 writes them:
                      slots, yanks, freezes, windows, one upgrade per deployment and package
  --policy unset      the same, and the service is started without PLAN_POLICY (its default)
  --steps N           calls per sequence (default 120);  --limit S  stop after S seconds (240)

Sequence k uses seed + k. The calls are those of tools/drive_s1.py with packages in the four
ecosystems, versions written several ways, yanks, freezes, `GET /exposures?ecosystem=`,
and yanks and freezes in parallel. Standard library only; written by the Spec Tester from
the spec text; it never reads or runs product code other than starting it.
Exit status: 0 no difference, 1 differences, 3 time limit reached.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import drive_s1 as base  # noqa: E402
import model_s1  # noqa: E402
from drive_s1 import TALLY, Owned, Service, show as show_s1, text  # noqa: E402
from model_s2 import ECOSYSTEMS, Model, vkey  # noqa: E402

PACKS = [("plain", "libz"), ("plain", "ssl"), ("wren", "libz"), ("wren", "ssl"), ("heron", "libz"),
         ("crane", "libz"), ("crane", "kern-el")]
VERSIONS = {      # some versions are written more than one way
    "plain": ["0.9.9", "1.0.0", "1.0.1", "1.2.0", "1.2.10", "1.10.0", "2.0.0", "3.0.0", "10.0.0"],
    "wren": ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-rc.1", "1.0.0-rc.1+b2", "1.0.0-1",
             "1.0.0", "1.0.0+b7", "1.2.0", "1.10.0-rc.2", "1.10.0", "2.0.0+exp.sha", "2.0.0", "3.0.0-0",
             "3.0.0-" + "a" * 58],
    "heron": ["1.0.dev2", "1.0a1", "1.0rc1", "1.0", "1.0.0", "1.0.post1", "1.2", "1.10", "2.0", "0!2.0.0",
              "2.1b3", "2.1", "2.1.0.0.0", "1!0.5"],
    "crane": ["1.0~rc1", "1.0", "1.0-0", "1.0-1", "1.0a", "1.0.1", "1.0+dfsg", "1.2", "1.02", "1.10-2",
              "2.0", "0:2.0", "2.000000001", "1:0.5"],
}
BAD = {
    "plain": ["1.0", "1.0.0.0", "01.0.0", "1.0.0-rc1", "v1.0.0", "", "1.0.1234567890", 1, None],
    "wren": ["1.0", "1.0.0-", "1.0.0-01", "1.0.0+", "1.0.0-a..b", "v1.0.0", "", "1.0.0-a_b", 1, None,
             "3.0.0-" + "a" * 59],
    "heron": ["1.2.3.4.5.6", "2.0rc", "2.0post1", "!2.0", "01.0", "2.0c1", "", "2.0a1.post2", None],
    "crane": ["a1", "1:", "1.2-", "01:1.2", "1.0000000001", "1_2", "", "1.2-3-4", None],
}
BAD_ECOSYSTEMS = ["Plain", "", None, 1, "npm", ["wren"]]
ADVISORIES = [f"A{n}" for n in range(1, 15)]
EVERY = [(pack, version) for pack in PACKS for version in VERSIONS[pack[0]]]


def show(step):
    if step["kind"] == "takeover":
        return f"takeover: {len(step['steps'])} stage-1 steps on the stage-1 service, its export imported"
    return show_s1(step)


class Run(base.Run):
    def __init__(self, service, exact, owned=None, old=None):
        super().__init__(service, exact, owned)
        self.model, self.old = Model(), old

    def play(self, step):
        out = super().play(step)
        if step["kind"] == "call" and step["path"] == "/plans" and not self.model.repeated and step["raw"]:
            try:
                day = json.loads(step["raw"])["day"]
            except (ValueError, TypeError, KeyError):
                day = None
            plan = self.model.plans.get(day) if type(day) is int else None
            if plan is not None and plan["upgrades"] and all("ecosystem" in u for u in plan["upgrades"]):
                ups = plan["upgrades"]
                TALLY["s2 plans with wren/heron/crane upgrades"] += any(u["ecosystem"] != "plain" for u in ups)
                TALLY["s2 plans where upgrades share a slot"] += Model.slots_of(ups) < len(ups)
                TALLY["s2 plans on a day with a frozen deployment"] += any(
                    self.model.frozen(d, day) for d in self.model.deployments)
        return out

    def play_takeover(self, step):
        if self.old is None:
            return []
        old = base.Run(Service(self.old.url), True, None)
        for number, one in enumerate(step["steps"], 1):
            out = old.play(one)
            if out:
                return [f"stage-1 service and stage-1 model differ at call {number} of the takeover: "
                        f"{show_s1(one)}"] + out
        status, raw = old.service.send("GET", "/_test/export", limit=10.0)
        if status != 200:
            return [f"GET /_test/export of the stage-1 service: {status} {text(raw)}"]
        status, answer = self.service.send("POST", "/_test/import", raw=raw, limit=10.0)
        if status != 204:
            return [f"POST /_test/import of a stage-1 export: service {status} {text(answer)}, wanted 204"]
        self.model, self.first = Model.from_stage_1(old.model), dict(old.first)
        TALLY["s2 takeovers of a stage-1 state"] += 1
        return []


class Maker(base.Maker):
    def named(self, ecosystem, package, version):
        body = {"package": package, "version": version}
        if ecosystem != "plain" or self.chance(0.5):        # without it the package is in plain
            body = dict(ecosystem=ecosystem, **body)
        if self.chance(0.03):
            body["ecosystem"] = self.pick(BAD_ECOSYSTEMS)
        return body

    def version(self, ecosystem, bad=0.07, foreign=0.05):
        if self.chance(bad):
            return self.pick(BAD[ecosystem])
        if self.chance(foreign):
            return self.pick(VERSIONS[self.pick(ECOSYSTEMS)])
        return self.pick(VERSIONS[ecosystem])

    def release(self, model):
        ecosystem, package = self.pick(PACKS)
        if self.chance(0.04):
            package = self.pick(base.BAD_NAMES)
        return self.call(model, "POST", "/releases", "feed",
                         dict(self.named(ecosystem, package, self.version(ecosystem)), day=self.day(model)))

    def ranges(self, ecosystem="plain"):
        made = []
        for _ in range(self.pick([1, 1, 1, 2, 2, 3])):
            low = None if self.chance(0.3) else self.pick(VERSIONS[ecosystem])
            high = None if self.chance(0.2) else self.pick(VERSIONS[ecosystem])
            if low is not None and high is not None and not self.chance(0.08):
                low, high = sorted((low, high), key=lambda v: vkey(ecosystem, v))
                if vkey(ecosystem, low) == vkey(ecosystem, high):
                    low = None
            made.append({"introduced": low, "fixed": high})
        if self.chance(0.07):
            made = self.pick([[], made * 11, [{"introduced": None}], "1.0.0",
                              [dict(made[0], last_affected="1.0.0")],
                              [{"introduced": self.pick(BAD[ecosystem]), "fixed": None}],
                              [{"introduced": None, "fixed": self.pick(VERSIONS[self.pick(ECOSYSTEMS)])}]])
        return made

    def advisory(self, model):
        ecosystem, package = self.pick(PACKS)
        body = {"advisory_id": self.pick(ADVISORIES), "package": package, "ranges": self.ranges(ecosystem),
                "severity": self.pick([0, 39, 40, 69, 70, 89, 90, 100, self.rng.randint(0, 100)]),
                "likelihood": self.pick([0, 120, 1000]), "day": self.day(model)}
        if ecosystem != "plain" or self.chance(0.5):
            body["ecosystem"] = self.pick(BAD_ECOSYSTEMS) if self.chance(0.03) else ecosystem
        if self.chance(0.04):
            body[self.pick(["severity", "likelihood"])] = self.pick([-1, 1001, "7", 7.0])
        return self.call(model, "POST", "/advisories", "feed", body)

    def plain_advisory(self, model):
        """An advisory many scans will meet: every version below a late fix, few severities."""
        ecosystem, package = self.pick(PACKS)
        late = sorted(VERSIONS[ecosystem], key=lambda v: vkey(ecosystem, v))[-6:]
        body = {"advisory_id": self.pick(ADVISORIES), "ecosystem": ecosystem, "package": package,
                "ranges": [{"introduced": None, "fixed": self.pick(late)}],
                "severity": self.pick([40, 70, 70, 90]), "likelihood": 120, "day": model.day}
        return self.call(model, "POST", "/advisories", "feed", body, plain=True)

    def scan(self, model, deployment_id=None, day=None):
        entries = []
        for ecosystem, package in self.rng.sample(PACKS, self.rng.randint(0, 5)):
            released = sorted(model.releases.get((ecosystem, package), {}).values())
            version = self.pick(released) if released and not self.chance(0.15) \
                else self.version(ecosystem, 0.03, 0.02)
            entries.append(self.named(ecosystem, package, version))
        if entries and self.chance(0.05):                   # one package twice, perhaps written another way
            entries.append(dict(entries[0], version=self.pick([entries[0]["version"], "1.0.0"])))
        if entries and self.chance(0.04):
            entries[0] = self.pick([dict(entries[0], note=1), {"package": entries[0]["package"]},
                                    dict(entries[0], ecosystem=self.pick(BAD_ECOSYSTEMS))])
        return self.call(model, "POST",
                         f"/deployments/{deployment_id or self.deployment_id(model)}/scans",
                         "scanner", {"day": self.day(model) if day is None else day,
                                     "packages": entries}, plain=day is not None)

    def released(self, model):
        return [(pack, one) for pack, texts in sorted(model.releases.items()) for one in sorted(texts.values())]

    def yank(self, model):
        known, roll = self.released(model), self.rng.random()
        if model.exposures and roll < 0.4:                  # the release the next plan would move to
            pair = self.pick(sorted(model.exposures))
            (ecosystem, package), closing = model.package_of(pair[1]), model.closing(pair)
            version = closing[0] if closing else self.pick(VERSIONS[ecosystem])
        elif model.yanked and roll < 0.55:                  # a second yank of the same release
            ecosystem, package, key = self.pick(sorted(model.yanked))
            version = model.releases[(ecosystem, package)][key]
        elif known and roll < 0.85:
            (ecosystem, package), version = self.pick(known)
            if self.chance(0.3):
                version = self.pick(VERSIONS[ecosystem])    # another writing of it, or not released
        else:
            ecosystem, package = self.pick(PACKS)
            version = self.version(ecosystem, 0.2)
        same = [one for one in VERSIONS[ecosystem] if vkey(ecosystem, one) == vkey(ecosystem, version)]
        if same and self.chance(0.3):
            version = self.pick(same)                       # the same version, perhaps written another way
        return self.call(model, "POST", "/yanks", "feed",
                         dict(self.named(ecosystem, package, version), day=self.day(model)))

    def freeze(self, model):
        day = self.day(model)
        base_day = day if type(day) is int else model.day
        start = base_day + self.pick([0, 0, 0, 1, 2, 5, -1])
        until = start + self.pick([0, 0, 1, 3, 7, 30, -1])
        deployment_id = self.pick(["d 1", "", 7, "x" * 65]) if self.chance(0.05) else self.deployment_id(model)
        body = {"deployment_id": deployment_id, "from": start, "until": until, "day": day}
        if self.chance(0.04):
            body[self.pick(["from", "until"])] = self.pick(["3", None, 2.0, True])
        return self.call(model, "POST", "/freezes", "ops" if self.chance(0.5) else self.team(model), body)

    def read(self, model):
        step = super().read(model)
        if step["path"].startswith("/exposures") and self.chance(0.45):
            if self.chance(0.15):         # alone: with another bad parameter the status is not the point
                step["path"] = "/exposures?ecosystem=" + self.pick(["", "npm", "PLAIN", "wren%20"])
            else:
                step["path"] += ("&" if "?" in step["path"] else "?") + "ecosystem=" + self.pick(ECOSYSTEMS)
        return step

    def retry(self, model):
        if self.keyed and self.chance(0.25):
            first = self.pick(self.keyed[-40:])
            if first["path"] in ("/yanks", "/freezes"):     # its key on the other new path
                other = self.freeze(model) if first["path"] == "/yanks" else self.yank(model)
                token = self.token_of(model, first["caller"]) or first["token"]
                return dict(other, key=first["key"], token=token)
        return super().retry(model)

    def batch(self, model, how=None):
        """Requests in flight whose answers do not depend on their order."""
        how = how or self.pick(["releases", "same key", "same release", "plans", "scans", "yanks", "freezes"])
        day, calls, before = model.day, [], len(self.keyed)
        many = self.rng.randint(4, 12)

        def plain(method, path, caller, body, key=None):
            call = self.call(model, method, path, caller, body, plain=True)
            return dict(call, key=key or call["key"])

        def one_release():
            (ecosystem, package), version = self.pick(EVERY)
            return dict(ecosystem=ecosystem, package=package, version=version, day=day)

        if how == "releases":
            seen = set()                  # never two writings of one version: the first one in names it
            for (ecosystem, package), version in self.rng.sample(EVERY, len(EVERY)):
                same = (ecosystem, package, vkey(ecosystem, version))
                if same not in seen and len(calls) < 32:
                    seen.add(same)
                    calls.append(plain("POST", "/releases", "feed",
                                       dict(ecosystem=ecosystem, package=package, version=version, day=day)))
        elif how == "same key" or (how == "plans" and not self.exact):
            body, key = one_release(), f"same-{self.count}"
            calls = [plain("POST", "/releases", "feed", body, key) for _ in range(many)]
        elif how == "same release":
            body = one_release()
            calls = [plain("POST", "/releases", "feed", body) for _ in range(many)]
        elif how == "plans":
            body = {"day": day, "slots": self.pick([1, 2, 5, 1000])}
            calls = [plain("POST", "/plans", "ops", body) for _ in range(many)]
        elif how == "yanks":
            known = self.released(model)
            if known:
                (ecosystem, package), version = self.pick(known)
                body = dict(ecosystem=ecosystem, package=package, version=version, day=day)
                calls = [plain("POST", "/yanks", "feed", body) for _ in range(many)]
        elif how == "freezes":            # R2-d: the same freeze under different keys, each 201
            if model.deployments:
                body = {"deployment_id": self.pick(sorted(model.deployments)), "from": day + 1,
                        "until": day + self.pick([1, 3]), "day": day}
                calls = [plain("POST", "/freezes", "ops", body) for _ in range(many)]
        else:
            for deployment_id in sorted(model.deployments)[:many]:
                calls.append(self.scan(model, deployment_id, day))
        if how in ("same release", "plans", "yanks"):
            del self.keyed[before:]       # which of these keys got the 2xx is the service's choice
        if len(calls) < 2:
            return self.read(model)
        return {"kind": "batch", "calls": calls}

    def takeover(self, many=45):
        """Stage-1 calls, made on a stage-1 model of its own; their keys are k100001 and up."""
        old, scratch = base.Maker(self.rng.randrange(10 ** 9), True, None), model_s1.Model()
        old.count = 100000
        steps = [old.reset()]
        starts = [lambda: old.batch(scratch, "releases")] + [lambda: old.plain_advisory(scratch)] * 3 \
            + [lambda: old.batch(scratch, "scans")]
        while len(steps) < many:
            if steps:
                last = steps[-1]
                for call in last["calls"] if last["kind"] == "batch" else [last]:
                    scratch.handle(call["method"], call["path"], call["token"], call["key"], call["raw"])
            step = starts.pop(0)() if starts else old.step(scratch)
            while step["kind"] not in ("call", "batch"):
                step = old.step(scratch)
            steps.append(step)
        self.keyed += old.keyed
        return {"kind": "takeover", "steps": steps}

    def step(self, model):
        if self.queue:
            return self.queue.pop(0)(model)
        kinds = [(self.tie, 1.5),
                 (self.release, 12), (self.advisory, 10), (self.plain_advisory, 5), (self.exploited, 4),
                 (self.scan, 16), (self.change, 4), (self.tokens, 4), (self.plan, 14), (self.read, 16),
                 (self.yank, 5), (self.freeze, 6), (self.retry, 9), (self.batch, 3.5),
                 (lambda m: {"kind": "export"}, 1.5), (lambda m: {"kind": "import"}, 1.5),
                 (lambda m: {"kind": "foreign", "raw": self.pick([
                     b"{}", b"[]", b'{"teams": []}', b"not json", b'{"version": 1, "state": {}}'])}, 0.8),
                 (lambda m: self.reset(spoiled=True), 1.2), (lambda m: self.reset(), 0.3),
                 (lambda m: self.call(m, "GET", self.pick(["/nothing", "/plans/7", "/yanks/libz", "/freezes/d1"]),
                                      "ops", plain=True), 0.6)]
        if self.owned is not None:
            kinds.append((lambda m: {"kind": "restart"}, 1.2))
        maker = self.rng.choices([kind for kind, _ in kinds], [weight for _, weight in kinds])[0]
        return maker(model)


# ---- sequences, differences and the shortest sequence that shows one ---------------------------
def differs(service, exact, owned, old, steps):
    run, out = Run(service, exact, owned, old), []
    for step in steps:
        out = run.play(step)
    return out


def shorten(service, exact, owned, old, steps, seconds=25.0):
    """Drops steps one at a time while the last one still differs."""
    deadline, kept = time.monotonic() + seconds, list(steps)
    at = len(kept) - 2
    while at >= 1 and time.monotonic() < deadline:
        trial = kept[:at] + kept[at + 1:]
        if differs(service, exact, owned, old, trial):
            kept = trial
        at -= 1
    return kept


def sequence(service, exact, owned, old, seed, steps, deadline, every):
    maker, run = Maker(seed, exact, owned), Run(service, exact, owned, old)
    played = [maker.reset()]
    out = run.play(played[0])
    starts = [lambda: maker.batch(run.model, "releases")] + [lambda: maker.plain_advisory(run.model)] * 6 \
        + [lambda: maker.batch(run.model, "scans")]
    if old is not None and every and seed % every == 0:
        starts.insert(0, maker.takeover)
    for start in starts:
        if not out:
            played.append(start())
            out = run.play(played[-1])
    while not out and len(played) < steps and time.monotonic() < deadline:
        played.append(maker.step(run.model))
        out = run.play(played[-1])
    if not out:
        return len(played), False
    print(f"DIFFERENCE seed={seed} step={len(played)}: {show(played[-1])}")
    for line in out:
        print(f"    {line}")
    short = shorten(service, exact, owned, old, played)
    again = differs(service, exact, owned, old, short)
    print(f"  shortest sequence found ({len(short)} steps)"
          + ("" if again else " - it did not differ when played again: order or timing") + ":")
    for number, step in enumerate(short, 1):
        print(f"    {number}. {show(step)}")
    sys.stdout.flush()
    return len(played), True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--src")
    parser.add_argument("--src1", help="the stage-1 source folder, for takeovers of a stage-1 state")
    parser.add_argument("--takeover-every", type=int, default=4)
    parser.add_argument("--policy", default="baseline")
    parser.add_argument("--module", default="app")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--sequences", type=int, default=20)
    parser.add_argument("--steps", type=int, default=120)
    parser.add_argument("--limit", type=float, default=240.0)
    args = parser.parse_args()
    if bool(args.url) == bool(args.src):
        parser.error("give --url of a running service, or --src to start one")
    deadline, exact = time.monotonic() + args.limit, args.policy == "baseline"
    owned = old = None
    done = calls = found = 0
    try:
        owned = Owned(args.src, args.policy, args.module) if args.src else None
        old = Owned(args.src1, "baseline") if args.src1 else None
        service = Service(owned.url if owned else args.url)
        for seed in range(args.seed, args.seed + args.sequences):
            if time.monotonic() >= deadline:
                break
            count, differed = sequence(service, exact, owned, old, seed, args.steps, deadline,
                                       args.takeover_every)
            done, calls, found = done + 1, calls + count, found + differed
    finally:
        for one in (owned, old):
            if one is not None:
                one.kill()
    late = done < args.sequences or time.monotonic() >= deadline
    print(f"{done} of {args.sequences} sequences from seed {args.seed}, {calls} steps, "
          f"{found} with a difference; plans compared "
          f"{'with the starting policy of stage 2' if exact else 'with rules 3 and 4 as stage 2 writes them'}"
          + (f"; TIME LIMIT of {args.limit:.0f} s reached" if late else ""))
    print("the model answered: " + ", ".join(f"{name} x{count}" for name, count in sorted(TALLY.items())))
    return 1 if found else 3 if late else 0


if __name__ == "__main__":
    sys.exit(main())
