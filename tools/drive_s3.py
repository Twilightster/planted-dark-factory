"""Play seeded random sequences of calls against the stage-3 reference model
(tools/model_s3.py) and a running stage-3 Exposure service, and print every difference with
its seed, its step and a short sequence of calls that shows it.

    python tools/drive_s3.py --src stage-3 --seed 1 --sequences 20
        starts the service itself from source (`python -m app` in --src) on a free port with a
        fresh data folder and PLAN_POLICY=<--policy>, restarts it in the middle of sequences
        (a hard kill) and stops it by its own process handle at the end.
    python tools/drive_s3.py --url http://127.0.0.1:<port> --seed 1 --sequences 20
    ... --src2 stage-2 --src1 stage-1
        also starts the stage-2 and the stage-1 service (PLAN_POLICY=baseline); every fourth
        sequence then begins with calls played against one of them and its own model, its export
        is imported into the stage-3 service, and the sequence goes on from that state (stage 3,
        "Upgrades": no requirements, earlier answers repeated as they were, the `as_of` floor).
    ... --no-as-of
        sends no `as_of` (for a service that does not read the past yet).

  --policy baseline   (default) every plan must equal the model's plan under "A starting
                      policy" of stage 3 (upgrades as a set). Where that text leaves a choice,
                      several sets with the fewest upgrades, the plan is checked by rules 3 and 4
                      instead and the model goes on from the service's plan.
  --policy <other>    every plan is checked against rules 3 and 4 as stage 3 writes them
  --policy unset      the same, and the service is started without PLAN_POLICY (its default)
  --steps N           calls per sequence (default 120);  --limit S  stop after S seconds (240)

Sequence k uses seed + k. The calls are those of tools/drive_s2.py, with `requires` on
releases (valid, invalid, in parallel), more packages per ecosystem, `as_of` on the three
reads (a past day, today, a later day, below the floor, not a day), and the example of
"Plans" built again and again with other names, versions and slots. Standard library only;
written by the Spec Tester from the spec text; it never reads or runs product code other
than starting it. Exit status: 0 no difference, 1 differences, 3 time limit reached.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import drive_s1 as base  # noqa: E402
import drive_s2 as two  # noqa: E402
import model_s1  # noqa: E402
import model_s2  # noqa: E402
from drive_s1 import TALLY, Owned, Service, parsed, show as show_s1, text  # noqa: E402
from drive_s2 import BAD, EVERY, PACKS, VERSIONS  # noqa: E402
from model_s2 import ECOSYSTEMS, vkey  # noqa: E402
from model_s3 import Model  # noqa: E402

for more in (("wren", "api"), ("wren", "worker"), ("plain", "api"), ("heron", "ssl")):
    if more not in PACKS:                 # the lists of drive_s2, longer: requirements need neighbours
        PACKS.append(more)
        EVERY.extend((more, version) for version in VERSIONS[more[0]])
BATCHES = ["releases", "same key", "same release", "plans", "scans", "yanks", "freezes"]


def show(step):
    if step["kind"] == "takeover":
        return (f"takeover: {len(step['steps'])} stage-{step['stage']} steps on the stage-{step['stage']} "
                f"service, its export imported")
    return show_s1(step)


def asked_plan(step):
    """(day, slots) of a POST /plans whose body is a lawful one, else None."""
    if step["method"] != "POST" or step["path"] != "/plans" or not step["raw"]:
        return None
    try:
        body = json.loads(step["raw"])
    except ValueError:
        return None
    if not isinstance(body, dict) or set(body) != {"day", "slots"}:
        return None
    day, slots = body["day"], body["slots"]
    if type(day) is not int or type(slots) is not int or day < 0 or not 0 <= slots <= 1000:
        return None
    return day, slots


class Tap:
    """The service, with its last answer kept."""

    def __init__(self, service):
        self.service, self.last = service, None

    def send(self, *args, **more):
        self.last = self.service.send(*args, **more)
        return self.last


class Run(two.Run):
    def __init__(self, service, exact, owned=None, olds=None):
        super().__init__(Tap(service), exact, owned, None)
        self.model, self.olds = Model(), olds or {}

    def play_call(self, step):
        model, asked, loose = self.model, asked_plan(step), False
        caller = model.tokens.get(step["token"]) if isinstance(step["token"], str) else None
        if self.exact and asked is not None:
            model.baseline(*asked)                   # the same state the call will meet
            loose = not model.sure
        if loose:
            self.exact = False                       # the text leaves the set open: rules 3 and 4 decide
        try:
            out = super().play_call(step)
        finally:
            if loose:
                self.exact = True
        if out or self.service.last is None:
            return out
        status, raw = self.service.last
        body = parsed(raw)
        if asked is not None and status == 201 and not model.repeated:
            TALLY["s3 plans that add a set of upgrades"] += model.sets > 0
            where = (repr(caller), step["key"])
            kept = model.keys.get(where)
            if loose and kept is not None and kept[2] == 201:
                model.keys[where] = kept[:3] + (body,)       # go on from the plan the service made
                model.plans[asked[0]] = body["plan"]
                TALLY["s3 plans where the text leaves the set open (checked by rules 3 and 4)"] += 1
        if status == 200 and step["method"] == "GET":
            split = urllib.parse.urlsplit(step["path"])
            as_of = dict(urllib.parse.parse_qsl(split.query, keep_blank_values=True)).get("as_of")
            if as_of is not None:
                TALLY["s3 as_of answered, a past day" if int(as_of) < model.day else "s3 as_of answered, today"] += 1
            if split.path == "/exposures" and isinstance(body, dict):
                rows = body.get("exposures", [])
                TALLY["s3 exposures read with two or more in via"] += sum(len(row.get("via", [])) > 1 for row in rows)
                TALLY["s3 exposures read with an empty via"] += sum(row.get("via") == [] for row in rows)
                TALLY["s3 exposures read with a via that is not its own package"] += sum(
                    row.get("via") not in ([], [row.get("package")]) for row in rows)
        return out

    def play_takeover(self, step):
        owned = self.olds.get(step["stage"])
        if owned is None:
            return []
        stage = step["stage"]
        old = (base.Run if stage == 1 else two.Run)(Service(owned.url), True, None)
        shown = show_s1 if stage == 1 else two.show
        for number, one in enumerate(step["steps"], 1):
            out = old.play(one)
            if out:
                return [f"stage-{stage} service and stage-{stage} model differ at call {number} of the "
                        f"takeover: {shown(one)}"] + out
        status, raw = old.service.send("GET", "/_test/export", limit=10.0)
        if status != 200:
            return [f"GET /_test/export of the stage-{stage} service: {status} {text(raw)}"]
        status, answer = self.service.send("POST", "/_test/import", raw=raw, limit=10.0)
        if status != 204:
            return [f"POST /_test/import of a stage-{stage} export: service {status} {text(answer)}, wanted 204"]
        self.model = (Model.from_stage_1 if stage == 1 else Model.from_stage_2)(old.model)
        self.first = dict(old.first)
        TALLY[f"s3 takeovers of a stage-{stage} state"] += 1
        return []


class Maker(two.Maker):
    def __init__(self, seed, exact, owned, as_of=True):
        super().__init__(seed, exact, owned)
        self.as_of, self.chains = as_of, 0

    # ---- requirements -----------------------------------------------------------------------------
    def span(self, ecosystem):
        low = None if self.chance(0.45) else self.pick(VERSIONS[ecosystem])
        high = None if self.chance(0.45) else self.pick(VERSIONS[ecosystem])
        if low is not None and high is not None and not self.chance(0.04):
            low, high = sorted((low, high), key=lambda v: vkey(ecosystem, v))
            if vkey(ecosystem, low) == vkey(ecosystem, high):
                low = None
        return {"introduced": low, "fixed": high}

    def requires(self, ecosystem, package, spoil=0.08):
        others = [name for eco, name in PACKS if eco == ecosystem and name != package]
        made = [{"package": name, "range": self.span(ecosystem)}
                for name in self.rng.sample(others, min(len(others), self.pick([0, 1, 1, 2, 3])))]
        if self.chance(0.1):
            made.append({"package": "ghost", "range": self.span(ecosystem)})     # no release of it, ever
        if self.chance(spoil):
            one = {"package": self.pick(others or ["ghost"]), "range": self.span(ecosystem)}
            made = self.pick([
                None, "libz", {}, [one["package"]], [one, dict(one)],
                [{"package": package, "range": one["range"]}],
                [dict(one, package=f"p{n}") for n in range(11)], [dict(one, package=f"p{n}") for n in range(10)],
                [{"package": one["package"]}], [dict(one, ecosystem=ecosystem)], [dict(one, range=None)],
                [dict(one, range=dict(one["range"], last_affected="1.0.0"))],
                [dict(one, range={"introduced": self.pick(BAD[ecosystem]), "fixed": None})],
                [dict(one, range={"introduced": None, "fixed": self.pick(VERSIONS[self.pick(ECOSYSTEMS)])})],
                [dict(one, package=self.pick(base.BAD_NAMES))]])
        return made

    def release(self, model):
        ecosystem, package = self.pick(PACKS)
        if self.chance(0.04):
            package = self.pick(base.BAD_NAMES)
        body = dict(self.named(ecosystem, package, self.version(ecosystem)), day=self.day(model))
        if self.chance(0.6):
            body["requires"] = self.requires(ecosystem, package)
        return self.call(model, "POST", "/releases", "feed", body)

    def batch(self, model, how=None):
        how = how or self.pick(BATCHES)
        if how != "releases":
            return super().batch(model, how)
        day, calls, seen = model.day, [], set()       # never two writings of one version
        for (ecosystem, package), version in self.rng.sample(EVERY, len(EVERY)):
            same = (ecosystem, package, vkey(ecosystem, version))
            if same not in seen and len(calls) < 36:
                seen.add(same)
                body = dict(ecosystem=ecosystem, package=package, version=version, day=day)
                if self.chance(0.55):
                    body["requires"] = self.requires(ecosystem, package, spoil=0.0)
                calls.append(self.call(model, "POST", "/releases", "feed", body, plain=True))
        return {"kind": "batch", "calls": calls}

    # ---- the past -----------------------------------------------------------------------------------
    def past(self, model):
        roll = self.rng.random()
        if roll < 0.66 and model.floor <= model.day:
            return self.rng.randint(model.floor, model.day)
        if roll < 0.76:
            return model.day
        if roll < 0.85:
            return model.day + self.pick([1, 2, 50])
        if roll < 0.93 and model.floor > 0:
            return self.rng.randint(0, model.floor - 1)       # below the floor of an import
        return self.pick(["", "x", "-1", "1.5", "1000000000000"])

    def read(self, model):
        step = super().read(model)
        path = step["path"]
        if self.as_of and not path.startswith(("/health", "/advisories")) and self.chance(0.5):
            step = dict(step, path=path + ("&" if "?" in path else "?") + "as_of="
                        + urllib.parse.quote(str(self.past(model))))
        return step

    # ---- the example of "Plans", with other names, versions and slots ------------------------------
    def chain(self, model):
        """A library with an advisory that only a newer version closes, and two packages whose
        releases require the library below that version (the old ones) or from it on (the new
        ones): the exposure closes only when the three move together. Thirteen calls or so:
        this one now, the rest queued."""
        if not model.deployments:
            return self.read(model)
        self.chains += 1
        eco, firsts = self.pick(ECOSYSTEMS), {}
        for one in VERSIONS[eco]:
            firsts.setdefault(vkey(eco, one), one)
        low, mid, high = (firsts[key] for key in sorted(self.rng.sample(sorted(firsts), 3)))
        lib, api, wrk = (f"c{self.chains}-{name}" for name in ("lib", "api", "wrk"))
        dep, tight = self.pick(sorted(model.deployments)), self.chance(0.6)

        def release(package, version, requires):
            return lambda m: self.call(m, "POST", "/releases", "feed", {
                "ecosystem": eco, "package": package, "version": version, "day": m.day,
                "requires": requires}, plain=True)

        def need(introduced, fixed):
            return [{"package": lib, "range": {"introduced": introduced, "fixed": fixed}}]

        def advisory(advisory_id, package):
            return lambda m: self.call(m, "POST", "/advisories", "feed", {
                "advisory_id": advisory_id, "ecosystem": eco, "package": package,
                "severity": self.pick([40, 70, 90]), "ranges": [{"introduced": None, "fixed": mid}],
                "likelihood": 120, "day": m.day}, plain=True)

        def plan_day(m):
            windows, day = m.deployments.get(dep, {}).get("windows", list(range(7))), m.day
            while day < m.day + 60 and (day in m.plans or day % 7 not in windows
                                        or (dep in m.deployments and m.frozen(dep, day))):
                day += 1
            return day

        def listed(m):
            path = f"/exposures?deployment_id={dep}"
            if self.as_of and m.day > m.floor and self.chance(0.5):
                path += f"&as_of={self.rng.randint(m.floor, m.day)}"
            return self.call(m, "GET", path, "ops", plain=True)

        calls = [release(lib, low, []), release(lib, mid, []), release(lib, high, []),
                 release(api, low, need(None, mid)), release(wrk, low, need(None, mid)),
                 release(api, mid, need(mid, None)), release(wrk, mid, need(mid, high if tight else None)),
                 advisory(f"C{self.chains}", lib)]
        if self.chance(0.25):
            calls.append(advisory(f"D{self.chains}", api))    # closed by one upgrade, lawful only in the set
        calls.append(lambda m: self.call(m, "POST", f"/deployments/{dep}/scans", "scanner", {
            "day": m.day, "packages": [{"ecosystem": eco, "package": name, "version": low}
                                       for name in (lib, api, wrk)]}, plain=True))
        calls.append(listed)
        if self.chance(0.15):
            calls.append(lambda m: self.call(m, "POST", "/yanks", "feed", {
                "ecosystem": eco, "package": lib, "version": mid, "day": m.day}, plain=True))
        slots = self.pick([2, 3, 3, 4, 1000])
        calls += [lambda m: self.call(m, "POST", "/plans", "ops", {"day": plan_day(m), "slots": slots}, plain=True),
                  listed]
        self.queue = calls[1:]
        return calls[0](model)

    def takeover(self, stage, many=45):
        """Calls of an earlier stage, made on a model of that stage; their keys are k100001 and up."""
        seed = self.rng.randrange(10 ** 9)
        old, scratch = (base.Maker(seed, True, None), model_s1.Model()) if stage == 1 \
            else (two.Maker(seed, True, None), model_s2.Model())
        old.count = 100000
        steps = [old.reset()]
        starts = [lambda: old.batch(scratch, "releases")] + [lambda: old.plain_advisory(scratch)] * 3 \
            + [lambda: old.batch(scratch, "scans")]
        while len(steps) < many:
            last = steps[-1]
            for call in last["calls"] if last["kind"] == "batch" else [last]:
                scratch.handle(call["method"], call["path"], call["token"], call["key"], call["raw"])
            step = starts.pop(0)() if starts else old.step(scratch)
            while step["kind"] not in ("call", "batch"):
                step = old.step(scratch)
            steps.append(step)
        self.keyed += old.keyed
        return {"kind": "takeover", "stage": stage, "steps": steps}

    def step(self, model):
        if not self.queue and self.chance(0.035):
            return self.chain(model)
        return super().step(model)


# ---- sequences, differences and the shortest sequence that shows one ---------------------------
def differs(service, exact, owned, olds, steps):
    run, out = Run(service, exact, owned, olds), []
    for step in steps:
        out = run.play(step)
    return out


def shorten(service, exact, owned, olds, steps, seconds=25.0):
    """Drops steps one at a time while the last one still differs."""
    deadline, kept = time.monotonic() + seconds, list(steps)
    at = len(kept) - 2
    while at >= 1 and time.monotonic() < deadline:
        trial = kept[:at] + kept[at + 1:]
        if differs(service, exact, owned, olds, trial):
            kept = trial
        at -= 1
    return kept


def sequence(service, exact, owned, olds, seed, steps, deadline, every, as_of):
    maker, run = Maker(seed, exact, owned, as_of), Run(service, exact, owned, olds)
    played = [maker.reset()]
    out = run.play(played[0])
    starts = [lambda: maker.batch(run.model, "releases")] + [lambda: maker.plain_advisory(run.model)] * 6 \
        + [lambda: maker.batch(run.model, "scans"), lambda: maker.chain(run.model)]
    if olds and every and seed % every == 0:
        stage = sorted(olds)[(seed // every) % len(olds)]
        starts.insert(0, lambda: maker.takeover(stage))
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
    short = shorten(service, exact, owned, olds, played)
    again = differs(service, exact, owned, olds, short)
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
    parser.add_argument("--src2", help="the stage-2 source folder, for takeovers of a stage-2 state")
    parser.add_argument("--takeover-every", type=int, default=4)
    parser.add_argument("--no-as-of", action="store_true", help="send no as_of")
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
    owned, olds = None, {}
    done = calls = found = 0
    try:
        owned = Owned(args.src, args.policy, args.module) if args.src else None
        for stage, src in ((1, args.src1), (2, args.src2)):
            if src:
                olds[stage] = Owned(src, "baseline")
        service = Service(owned.url if owned else args.url)
        for seed in range(args.seed, args.seed + args.sequences):
            if time.monotonic() >= deadline:
                break
            count, differed = sequence(service, exact, owned, olds, seed, args.steps, deadline,
                                       args.takeover_every, not args.no_as_of)
            done, calls, found = done + 1, calls + count, found + differed
    finally:
        for one in [owned] + list(olds.values()):
            if one is not None:
                one.kill()
    late = done < args.sequences or time.monotonic() >= deadline
    print(f"{done} of {args.sequences} sequences from seed {args.seed}, {calls} steps, "
          f"{found} with a difference; as_of {'not sent' if args.no_as_of else 'sent'}; plans compared "
          f"{'with the starting policy of stage 3' if exact else 'with rules 3 and 4 as stage 3 writes them'}"
          + (f"; TIME LIMIT of {args.limit:.0f} s reached" if late else ""))
    print("the model answered: " + ", ".join(f"{name} x{count}" for name, count in sorted(TALLY.items())))
    return 1 if found else 3 if late else 0


if __name__ == "__main__":
    sys.exit(main())
