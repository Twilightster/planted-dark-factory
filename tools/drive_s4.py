"""Play seeded random sequences of calls against the stage-4 reference model
(tools/model_s4.py) and a running stage-4 Exposure service, and print every difference with
its seed, its step and a short sequence of calls that shows it.

    python tools/drive_s4.py --src stage-4 --seed 1 --sequences 20
        starts the service itself from source (`python -m app` in --src) on a free port with a
        fresh data folder and PLAN_POLICY=<--policy>, restarts it in the middle of sequences
        (a hard kill) and stops it by its own process handle at the end.
    python tools/drive_s4.py --url http://127.0.0.1:<port> --seed 1 --sequences 20
    ... --src3 stage-3 --src2 stage-2 --src1 stage-1
        also starts the services of the earlier stages (PLAN_POLICY=baseline); every third
        sequence then begins with calls played against one of them and its own model, its export
        is imported into the stage-4 service, and the sequence goes on from that state (stage 4,
        "Upgrades": never amended or withdrawn, no acceptances, earlier answers repeated as they
        were, a scan dated before the document's highest day is stale, `known` starts there).

  --policy baseline   (default) every plan must equal the model's plan under the starting
                      policy ("The policy of stage 3 applies, with every open exposure accepted
                      on the plan's day left off the list"), upgrades as a set. Where the text
                      leaves the set open the plan is checked by rules 3 and 4 instead.
  --policy <other>    every plan is checked against rules 3 and 4 ("Rule 4 does not count an
                      exposure accepted on the plan's day")
  --policy unset      the same, and the service is started without PLAN_POLICY (its default)
  --steps N           calls per sequence (default 120);  --limit S  stop after S seconds (240)

Sequence k uses seed + k. The calls are those of tools/drive_s3.py (valid, invalid, repeated,
in parallel, exports, imports, restarts) and what stage 4 adds:

  amendments and withdrawals    valid, without `ranges` and `severity`, with a field too many,
                                ranges of another ecosystem, on an unknown and on a withdrawn
                                advisory, the same one many times in parallel
  flags with `since`            the day of publication, the day before it, the flag's day, the
                                day after it, null, not a day
  late scans                    1 to 14 days back, 15 and more for the refusal, of every
                                deployment in parallel
  `known` with `as_of`          on /exposures and /summary: from `as_of` to the highest day,
                                below `as_of`, above the highest day, not a day, without `as_of`
  acceptances                   by ops, the own team, another team; no exposure, unknown ids,
                                `until` below `day`; one key and many keys in parallel
  plans                         two plans on two days with no scan in between (the upgrades of
                                the first are not carried out), plans on a day an exposure is
                                accepted

and a chain that restates an exposure the way "Exposures over time" tells it: a scan that
moves the day on, a late scan in between that closes the exposure, an amendment, a flag with
`since`, an acceptance, two plans, a withdrawal, with reads of then and now after each.

Every answer is compared, and so is every GET of exposures, summary and deployments, with and
without `as_of` and `known`. Standard library only; written by the Spec Tester from the spec text; it
never reads or runs product code other than starting it. Exit status: 0 no difference,
1 differences, 3 time limit reached.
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
import drive_s3 as three  # noqa: E402
import model_s3  # noqa: E402
from drive_s1 import TALLY, Owned, Service, parsed, text  # noqa: E402
from drive_s3 import asked_plan, show  # noqa: E402
from model_s4 import LATE, Model  # noqa: E402

NEW_BATCHES = ["late scans", "one acceptance", "acceptances", "withdrawals", "amendments"]
SEVERITIES = [0, 39, 40, 69, 70, 89, 90, 100]


def day_of(step):
    try:
        day = json.loads(step["raw"])["day"]
    except (ValueError, TypeError, KeyError):
        return None
    return day if type(day) is int else None


class Run(three.Run):
    def __init__(self, service, exact, owned=None, olds=None):
        super().__init__(service, exact, owned, olds)
        self.model = Model()

    def play_takeover(self, step):
        stage = step["stage"]
        owned = self.olds.get(stage)
        if owned is None:
            return []
        old = {1: lambda: base.Run(Service(owned.url), True, None),
               2: lambda: two.Run(Service(owned.url), True, None),
               3: lambda: three.Run(Service(owned.url), True, None, None)}[stage]()
        shown = {1: base.show, 2: two.show, 3: three.show}[stage]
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
        self.model = {1: Model.from_stage_1, 2: Model.from_stage_2, 3: Model.from_stage_3}[stage](old.model)
        self.first = dict(old.first)
        TALLY[f"s4 takeovers of a stage-{stage} state"] += 1
        return []

    def play_call(self, step):
        model, asked, before = self.model, asked_plan(step), self.model.day
        earlier = {json.dumps(one, sort_keys=True) for day, plan in model.plans.items()
                   for one in plan["upgrades"] if asked is None or day != asked[0]}
        out = super().play_call(step)
        if out or self.service.last is None:
            return out
        status, raw = self.service.last
        body, repeated = parsed(raw), model.repeated
        split = urllib.parse.urlsplit(step["path"])
        pairs = urllib.parse.parse_qsl(split.query, keep_blank_values=True)
        if step["method"] == "POST" and not repeated:
            day = day_of(step)
            if status == 200 and split.path.endswith("/scans") and day is not None and day < before:
                TALLY["s4 late scans accepted"] += 1
                TALLY["s4 late scans accepted, 14 days back"] += day == before - LATE
            if asked is not None and status == 201:
                made = model.plans.get(asked[0], {}).get("upgrades", [])
                TALLY["s4 plans on a day with an accepted exposure"] += \
                    len(model.unaccepted(asked[0])) < len(model.exposures)
                TALLY["s4 plans with an upgrade an earlier plan held too (not carried out)"] += any(
                    json.dumps(one, sort_keys=True) in earlier for one in made)
        names = dict(pairs)
        if step["method"] == "GET" and status == 422 and names.get("known", "").isdigit()                 and names.get("as_of", "").isdigit() and split.path in ("/exposures", "/summary"):
            TALLY["s4 known refused below the imported document's day"] +=                 int(names["as_of"]) <= int(names["known"]) < model.start
        if step["method"] == "GET" and status == 200:
            if "known" in names and split.path in ("/exposures", "/summary"):
                TALLY["s4 known answered"] += 1
                TALLY["s4 known answered, below the highest day"] += int(names["known"]) < model.day
                bare = urllib.parse.urlencode([pair for pair in pairs if pair[0] != "known"])
                other = model.handle("GET", split.path + "?" + bare, step["token"], None, None)
                TALLY["s4 known answered, and the answer without it is another"] += other[1] != body
            if split.path == "/exposures" and isinstance(body, dict):
                rows = body.get("exposures", [])
                TALLY["s4 exposures read while accepted"] += sum(
                    row.get("accepted_until") is not None for row in rows)
        return out


class Maker(three.Maker):
    # ---- days ---------------------------------------------------------------------------------------
    def late(self, model):
        """A day for a late scan: mostly 1 to 14 below the highest day, sometimes 15 and more."""
        roll = self.rng.random()
        if roll < 0.55:
            back = self.rng.randint(1, LATE)
        elif roll < 0.75:
            back = LATE
        elif roll < 0.92:
            back = LATE + 1
        else:
            back = LATE + self.pick([2, 3, 30])
        return max(0, model.day - back)

    def free_day(self, model, start):
        day = start
        while day in model.plans:
            day += 1
        return day

    # ---- one call of each new kind --------------------------------------------------------------------
    def scan(self, model, deployment_id=None, day=None):
        if day is None and self.chance(0.3):
            day = self.late(model)
        return super().scan(model, deployment_id, day)

    def some_advisory(self, model, unknown=0.07):
        if self.chance(unknown) or not model.advisories:
            return "ZZ"
        if model.exposures and self.chance(0.5):       # one that an exposure hangs on
            return self.pick(sorted(model.exposures))[1]
        return self.pick(sorted(model.advisories))

    def exploited(self, model):
        advisory_id, day = self.some_advisory(model, 0.08), self.day(model)
        body, top = {"day": day}, day if type(day) is int else model.day
        published = model.advisories.get(advisory_id, {}).get("published_day", 0)
        if self.chance(0.65):
            roll = self.rng.random()
            if roll < 0.3:
                body["since"] = self.rng.randint(0, max(0, top))
            elif roll < 0.5:
                body["since"] = min(published, max(0, top))
            elif roll < 0.65:
                body["since"] = max(0, published - 1)             # before_publication, unless day 0
            elif roll < 0.78:
                body["since"] = top
            elif roll < 0.88:
                body["since"] = top + 1
            else:
                body["since"] = self.pick([None, "3", -1, 2.0, True])
        return self.call(model, "POST", f"/advisories/{advisory_id}/exploited", "feed", body)

    def amend(self, model):
        advisory_id = self.some_advisory(model)
        ecosystem = model.advisories.get(advisory_id, {}).get("ecosystem", "plain")
        body, roll = {"day": self.day(model)}, self.rng.random()
        if roll < 0.4 or roll >= 0.8:
            body["severity"] = self.pick(SEVERITIES + [self.rng.randint(0, 100)])
        if 0.4 <= roll < 0.95:
            other = self.pick([eco for eco in three.ECOSYSTEMS if eco != ecosystem])
            body["ranges"] = self.ranges(other if self.chance(0.05) else ecosystem)
        if self.chance(0.04):
            body.update(self.pick([{"likelihood": 120}, {"package": "libz"}, {"severity": 101},
                                   {"severity": "70"}, {"ranges": None}, {"ecosystem": ecosystem}]))
        return self.call(model, "POST", f"/advisories/{advisory_id}/amendments", "feed", body)

    def withdraw(self, model):
        body = {"day": self.day(model)}
        if self.chance(0.05):
            body.update(self.pick([{"severity": 0}, {"since": 0}, {"reason": "x"}]))
        return self.call(model, "POST", f"/advisories/{self.some_advisory(model)}/withdrawal", "feed", body)

    def accept(self, model):
        day = self.day(model)
        start, roll = day if type(day) is int else model.day, self.rng.random()
        if model.exposures and roll < 0.65:
            deployment_id, advisory_id = self.pick(sorted(model.exposures))
        else:                                              # mostly no open exposure, or an unknown id
            deployment_id = self.deployment_id(model, 0.15)
            advisory_id = self.pick(sorted(model.advisories) + ["ZZ"])
        until = start + self.pick([0, 0, 1, 3, 7, 30, 200, -1])
        found = model.deployments.get(deployment_id)
        if found is not None and self.chance(0.5):
            caller = ("team", found["team_id"])
        else:
            caller = "ops" if self.chance(0.5) else self.team(model)
        body = {"deployment_id": deployment_id, "advisory_id": advisory_id, "until": until, "day": day}
        if self.chance(0.05):
            body[self.pick(["deployment_id", "advisory_id", "until"])] = self.pick(["d 1", "", 7, None, "3", 2.0])
        return self.call(model, "POST", "/acceptances", caller, body)

    def accept_twice(self, model):
        """Two acceptances of one pair that cover the same days: "the highest `until` among the
        acceptances covering the day read"."""
        if not model.exposures:
            return self.accept(model)
        deployment_id, advisory_id = self.pick(sorted(model.exposures))
        first, second = self.pick([(7, 1), (1, 7), (3, 0), (0, 30), (30, 2), (2, 2)])

        def accept(more):
            return lambda m: self.call(m, "POST", "/acceptances", "ops", {
                "deployment_id": deployment_id, "advisory_id": advisory_id, "until": m.day + more,
                "day": m.day}, plain=True)

        def listed(m):
            return self.call(m, "GET", "/exposures", "ops", plain=True)

        self.queue = [listed, accept(second), listed,
                      lambda m: self.call(m, "GET", "/summary", "ops", plain=True),
                      lambda m: self.call(m, "POST", "/plans", "ops", {
                          "day": self.free_day(m, m.day + self.pick([0, 1, 2, 3])), "slots": 1000}, plain=True),
                      listed, lambda m: self.call(m, "GET", "/summary", "ops", plain=True)]
        return accept(first)(model)

    def plans_twice(self, model):
        """Two plans on two days and no scan in between: "the deployment runs what it ran before"."""
        slots = self.pick([1, 2, 3, 1000])

        def plan(gap):
            return lambda m: self.call(m, "POST", "/plans", "ops", {
                "day": self.free_day(m, m.day + gap), "slots": slots}, plain=True)

        self.queue = [lambda m: self.call(m, "GET", "/exposures", "ops", plain=True),
                      plan(self.pick([1, 1, 2, 7])),
                      lambda m: self.call(m, "GET", "/summary", "ops", plain=True)]
        return plan(0)(model)

    # ---- the past, and what was known ----------------------------------------------------------------
    def known(self, model, as_of):
        if not (isinstance(as_of, str) and as_of.isdigit() and len(as_of) < 9):
            return model.day
        day, roll = int(as_of), self.rng.random()
        if day < model.start and self.chance(0.2):                 # below the imported document's day: 422
            return self.rng.randint(day, model.start - 1)
        if roll < 0.55:                                            # after an import: from the document's day
            return self.rng.randint(max(day, model.start), model.day) if day <= model.day else day
        if roll < 0.7:
            return day
        if roll < 0.8:
            return model.day
        if roll < 0.87:
            return day - 1 if day > 0 else model.day + 1          # below as_of
        if roll < 0.94:
            return model.day + self.pick([1, 2, 50])              # above the highest day
        return self.pick(["", "x", "-1", "1.5", "1000000000000"])

    def read(self, model):
        step = super().read(model)
        if not self.as_of:
            return step
        split = urllib.parse.urlsplit(step["path"])
        as_of = dict(urllib.parse.parse_qsl(split.query, keep_blank_values=True)).get("as_of")
        more = None
        if split.path in ("/exposures", "/summary"):
            if as_of is not None and self.chance(0.6):
                more = self.known(model, as_of)
            elif as_of is None and self.chance(0.04):
                more = model.day                                   # `known` without `as_of`
        elif split.path.startswith("/deployments/") and as_of is not None and self.chance(0.04):
            more = self.known(model, as_of)                        # not a parameter of this read
        if more is not None:
            step = dict(step, path=step["path"] + ("&" if split.query else "?") + "known="
                        + urllib.parse.quote(str(more)))
        return step

    def then(self, model, path, back=8):
        """A read of a day not long ago, as known on a day from then to now."""
        if not self.as_of:
            return self.call(model, "GET", path, "ops", plain=True)
        as_of = self.rng.randint(max(model.floor, model.day - back), model.day) if model.floor <= model.day \
            else model.day
        path += ("&" if "?" in path else "?") + f"as_of={as_of}"
        if not path.startswith("/deployments") and self.chance(0.75):
            path += f"&known={self.rng.randint(max(as_of, model.start), model.day)}"
        return self.call(model, "GET", path, "ops", plain=True)

    def before(self, model):
        """A read of a day the imported document already held, as known below, on and after the
        document's highest day: "`known` must be at least that day" ("Upgrades")."""
        as_of = self.rng.randint(min(model.floor, model.start), model.start)
        path = self.pick(["/exposures", "/summary", "/exposures", "/summary",
                          "/deployments/" + self.deployment_id(model, 0.05)]) + f"?as_of={as_of}"
        if not path.startswith("/deployments") and self.chance(0.7):
            path += f"&known={self.rng.randint(as_of, min(model.day, model.start + 1))}"
        return self.call(model, "GET", path, "ops", plain=True)

    # ---- "Exposures over time", with whatever exposure there is ----------------------------------------
    def restate(self, model):
        """An open exposure, told again: a scan that moves the day on, a late scan in between that
        closes it (so it opens again on the later scan's day), an amendment, a flag with `since`,
        an acceptance, two plans, sometimes a withdrawal; reads of then and now after each."""
        if not model.exposures:
            return self.scan(model)
        dep, adv = self.pick(sorted(model.exposures))
        name = (model.advisories[adv]["ecosystem"], model.advisories[adv]["package"])
        gap, back = self.pick([2, 3, 5, 9]), self.pick([1, 1, 2, 4, LATE, LATE + 1])

        def entries(m, without=False):
            packs = m.deployments.get(dep, {}).get("packages", {})
            return [{"ecosystem": eco, "package": package, "version": version}
                    for (eco, package), version in sorted(packs.items())
                    if not (without and (eco, package) == name)]

        def scan(day_of_it, without=False):
            return lambda m: self.call(m, "POST", f"/deployments/{dep}/scans", "scanner", {
                "day": max(0, day_of_it(m)), "packages": entries(m, without)}, plain=True)

        def listed(m):
            return self.then(m, f"/exposures?deployment_id={dep}", back + gap + 1)

        def feed(what, body):
            return lambda m: self.call(m, "POST", f"/advisories/{adv}/{what}", "feed", body(m), plain=True)

        def accept(m):
            found = m.deployments.get(dep)
            caller = ("team", found["team_id"]) if found is not None and self.chance(0.5) else "ops"
            return self.call(m, "POST", "/acceptances", caller, {
                "deployment_id": dep, "advisory_id": adv, "until": m.day + self.pick([0, 1, 2, 6]),
                "day": m.day}, plain=True)

        def plan(gap_of_it):
            return lambda m: self.call(m, "POST", "/plans", "ops", {
                "day": self.free_day(m, m.day + gap_of_it), "slots": self.pick([1, 3, 1000])}, plain=True)

        def summed(m):
            return self.then(m, "/summary", back + gap + 1)

        calls = [scan(lambda m: m.day + gap), scan(lambda m: m.day - back, without=True), listed, summed,
                 lambda m: self.call(m, "GET", f"/deployments/{dep}?as_of={max(m.floor, m.day - back)}",
                                     "ops", plain=True),
                 feed("amendments", lambda m: {"day": m.day + self.pick([0, 1]),
                                               "severity": self.pick(SEVERITIES)}),
                 listed, summed,
                 feed("exploited", lambda m: {"day": m.day + 1, "since": max(0, m.day - self.pick([0, 1, 3, 6]))}),
                 listed, accept, listed, summed, plan(0), plan(self.pick([1, 2, 7])), listed]
        if self.chance(0.4):
            calls += [feed("withdrawal", lambda m: {"day": m.day + self.pick([0, 1])}), listed, summed,
                      feed("amendments", lambda m: {"day": m.day, "severity": 50})]
        self.queue = calls[1:]
        return calls[0](model)

    # ---- in parallel ------------------------------------------------------------------------------------
    def batch(self, model, how=None):
        how = how or self.pick(three.BATCHES + NEW_BATCHES)
        if how not in NEW_BATCHES:
            return super().batch(model, how)
        day, calls, before = model.day, [], len(self.keyed)
        many = self.rng.randint(4, 12)

        def plain(method, path, caller, body, key=None):
            call = self.call(model, method, path, caller, body, plain=True)
            return dict(call, key=key or call["key"])

        if how == "late scans":                        # of different deployments: no order between them
            late = max(0, day - self.pick([1, 2, 5, LATE, LATE, LATE + 1]))
            for deployment_id in sorted(model.deployments)[:many]:
                calls.append(self.scan(model, deployment_id, late))
        elif how in ("one acceptance", "acceptances"):
            if model.exposures:
                deployment_id, advisory_id = self.pick(sorted(model.exposures))
                body = {"deployment_id": deployment_id, "advisory_id": advisory_id,
                        "until": day + self.pick([0, 3]), "day": day}
                key = f"same-{self.count}" if how == "one acceptance" else None
                calls = [plain("POST", "/acceptances", "ops", body, key) for _ in range(many)]
        elif model.advisories:
            advisory_id = self.some_advisory(model, 0.0)
            if how == "withdrawals":                   # one 200, the others 409 withdrawn
                calls = [plain("POST", f"/advisories/{advisory_id}/withdrawal", "feed", {"day": day})
                         for _ in range(many)]
                del self.keyed[before:]                # which key got the 200 is the service's choice
            else:                                      # R4-f: the same amendment again is accepted
                body = {"day": day, "severity": self.pick(SEVERITIES)}
                calls = [plain("POST", f"/advisories/{advisory_id}/amendments", "feed", body)
                         for _ in range(many)]
        if len(calls) < 2:
            return self.read(model)
        return {"kind": "batch", "calls": calls}

    def takeover(self, stage, many=45):
        """Calls of an earlier stage, made on a model of that stage; their keys are k100001 and up."""
        if stage != 3:
            return super().takeover(stage, many)
        old, scratch = three.Maker(self.rng.randrange(10 ** 9), True, None), model_s3.Model()
        old.count = 100000
        steps = [old.reset()]
        starts = [lambda: old.batch(scratch, "releases")] + [lambda: old.plain_advisory(scratch)] * 3 \
            + [lambda: old.batch(scratch, "scans"), lambda: old.chain(scratch)]
        while len(steps) < many:
            last = steps[-1]
            for call in last["calls"] if last["kind"] == "batch" else [last]:
                scratch.handle(call["method"], call["path"], call["token"], call["key"], call["raw"])
            step = starts.pop(0)() if starts else old.step(scratch)
            while step["kind"] not in ("call", "batch"):
                step = old.step(scratch)
            steps.append(step)
        self.keyed += old.keyed
        return {"kind": "takeover", "stage": 3, "steps": steps}

    def step(self, model):
        if not self.queue and self.as_of and model.start > 0 and self.chance(0.04):
            return self.before(model)
        if not self.queue:
            roll = self.rng.random()
            for share, maker in ((0.06, self.amend), (0.03, self.withdraw), (0.06, self.accept), (0.03, self.accept_twice),
                                 (0.03, self.plans_twice), (0.03, self.restate)):
                if roll < share:
                    return maker(model)
                roll -= share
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
        + [lambda: maker.batch(run.model, "scans"), lambda: maker.restate(run.model)]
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
    for stage in (1, 2, 3):
        parser.add_argument(f"--src{stage}", help=f"the stage-{stage} source folder, for takeovers of its state")
    parser.add_argument("--takeover-every", type=int, default=3)
    parser.add_argument("--no-as-of", action="store_true", help="send no as_of and no known")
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
        for stage, src in ((1, args.src1), (2, args.src2), (3, args.src3)):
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
          f"{found} with a difference; as_of and known {'not sent' if args.no_as_of else 'sent'}; plans compared "
          f"{'with the starting policy of stage 4' if exact else 'with rules 3 and 4 as stage 4 writes them'}"
          + (f"; TIME LIMIT of {args.limit:.0f} s reached" if late else ""))
    print("the model answered: " + ", ".join(f"{name} x{count}" for name, count in sorted(TALLY.items())))
    return 1 if found else 3 if late else 0


if __name__ == "__main__":
    sys.exit(main())
