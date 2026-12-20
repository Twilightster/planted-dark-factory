"""Plan checker for stage 3: rules 3 and 4 of §1 as spec/stage-3.md "Plans" states them.

Written by the Reviewer from spec/stage-3.md "Plans", with stage-1 §1 rule 3 and the stage-2
"Plans", "Yanks" and "Freezes" sentences it builds on. It never imports or reads product code.
Version orders come from tools/model_s2.py (the Spec Tester's, written from the text alone).

    python tools/plan_check_s3.py EXPORT.json PLAN.json      # exit 0 lawful, 1 a rule broken
    from plan_check_s3 import State, check; check(State.from_export(doc), plan_body) -> None | str

EXPORT is the body of GET /_test/export taken at the moment of the plan request (a plan changes
no fleet state, so an export taken right after it is the same fleet). PLAN is the 201 body
{"plan": {"day", "slots", "upgrades"}}. The checker reports the FIRST rule broken, in this order:

  rule 3 s1  window includes the day; not frozen (stage 2); a package the deployment runs;
             a released version newer than the one it runs; not yanked (stage 2)
  rule 3 s2  at most one upgrade per deployment and package; at most `slots` slots (stage 2:
             a wren/heron/crane package and version is one slot across deployments, plain one each)
  rule 3 s3  after each deployment's upgrades are carried out together, every requirement of an
             upgraded package holds, and so does every requirement on an upgraded package
  rule 4     fewer than `slots` slots only when no set of upgrades of ONE deployment, which rule 3
             allows to be added to the plan together, would close an open exposure

Readings (DECISIONS.md): a requirement holds when the deployment runs the required package at a
version inside the range; a required package it does not run does not hold (S3 reading 1). A
running version with no release requires nothing. "Open exposure": open in the export and not
already closed by the plan's own upgrades.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_s2 import inside, vkey  # noqa: E402  (version orders only)

SEARCH_LIMIT = 200_000                 # nodes per rule-4 search before it answers "undecided"


class State:
    """The fleet as the plan saw it: neutral form, packages keyed (ecosystem, name)."""

    def __init__(self):
        self.deployments = {}      # id -> {"windows": set, "runs": {(eco, pkg): text}}
        self.releases = {}         # (eco, pkg) -> {vkey: text as released}
        self.requires = {}         # (eco, pkg, vkey) -> [{"package", "range"}]
        self.yanked = set()        # (eco, pkg, vkey)
        self.freezes = {}          # id -> [(from, until)]
        self.advisories = {}       # id -> ((eco, pkg), ranges)
        self.open = []             # [(deployment_id, advisory_id)]

    @staticmethod
    def split(name):
        eco, _, pkg = name.partition("/")
        return eco, pkg

    @classmethod
    def from_export(cls, doc):
        s, st = cls(), doc["state"] if "state" in doc else doc
        for dep_id, d in st["deployments"].items():
            s.deployments[dep_id] = {"windows": set(d["windows"]),
                                     "runs": {cls.split(k): v for k, v in d["packages"].items()}}
        for name, versions in st["releases"].items():
            p = cls.split(name)
            s.releases[p] = {vkey(p[0], text): text for text in versions}
        for name, versions in st.get("requires", {}).items():
            p = cls.split(name)
            for text, reqs in versions.items():
                s.requires[p + (vkey(p[0], text),)] = reqs
        for name, text, *_ in st.get("yanks", []):
            p = cls.split(name)
            s.yanked.add(p + (vkey(p[0], text),))
        for dep_id, start, until, *_ in st.get("freezes", []):
            s.freezes.setdefault(dep_id, []).append((start, until))
        for adv_id, a in st["advisories"].items():
            s.advisories[adv_id] = (cls.split(a["package"]), a["ranges"])
        s.open = sorted((d, a) for d, advs in st["open"].items() for a in advs)
        return s

    # ---- facts ---------------------------------------------------------------------------
    def frozen(self, dep_id, day):
        return any(a <= day <= b for a, b in self.freezes.get(dep_id, ()))

    def can_plan(self, dep_id, day):
        return day % 7 in self.deployments[dep_id]["windows"] and not self.frozen(dep_id, day)

    def candidates(self, dep_id, p):
        """Released, not yanked versions newer than the one run, oldest first."""
        runs = vkey(p[0], self.deployments[dep_id]["runs"][p])
        return [(k, t) for k, t in sorted(self.releases.get(p, {}).items())
                if k > runs and p + (k,) not in self.yanked]

    def reqs_of(self, p, text):
        return self.requires.get(p + (vkey(p[0], text),), [])

    def broken_requirement(self, dep_id, moved):
        """Rule 3 s3 on the state after `moved` {(eco,pkg): text} of dep_id are carried out
        together. Returns (description, other end (eco,pkg)) of the first broken one, or None."""
        after = dict(self.deployments[dep_id]["runs"])
        after.update(moved)
        for p in sorted(moved):                                    # requirements OF p
            for r in self.reqs_of(p, after[p]):
                q = (p[0], r["package"])
                if q not in after:
                    return (f"{p[0]} {p[1]} {after[p]} requires {r['package']}, which "
                            f"{dep_id} does not run", None)
                if not inside(p[0], after[q], [r["range"]]):
                    return (f"{p[0]} {p[1]} {after[p]} requires {r['package']} in {r['range']}, "
                            f"but it would run {after[q]}", q)
        for y in sorted(after):                                    # requirements ON p
            for r in self.reqs_of(y, after[y]):
                p = (y[0], r["package"])
                if p in moved and not inside(p[0], after[p], [r["range"]]):
                    return (f"{y[0]} {y[1]} {after[y]} requires {r['package']} in {r['range']}, "
                            f"but it would run {after[p]}", y)
        return None


def slots_of(upgrades):
    """Stage 2 "Plans": plain, one slot each; else one per (ecosystem, package, version)."""
    shared = {(u["ecosystem"], u["package"], vkey(u["ecosystem"], u["version"]))
              for u in upgrades if u["ecosystem"] != "plain"}
    return sum(1 for u in upgrades if u["ecosystem"] == "plain") + len(shared)


def closes(state, dep_id, adv_id, moved):
    p, ranges = state.advisories[adv_id]
    return p in moved and not inside(p[0], moved[p], ranges)


def check(state, body, search_limit=SEARCH_LIMIT):
    """None when the plan is lawful, else the first rule broken as one line."""
    try:
        plan = body["plan"]
        day, slots, ups = plan["day"], plan["slots"], plan["upgrades"]
        assert isinstance(ups, list)
        for u in ups:
            assert set(u) == {"deployment_id", "ecosystem", "package", "version"}
    except (KeyError, TypeError, AssertionError):
        return "form: the answer is not {plan: {day, slots, upgrades: [{deployment_id, ecosystem, package, version}]}}"
    # ---- rule 3, first sentence (+ stage-2 freezes and yanks) -------------------------------
    for u in ups:
        dep_id, p, text = u["deployment_id"], (u["ecosystem"], u["package"]), u["version"]
        d = state.deployments.get(dep_id)
        if d is None:
            return f"rule 3 s1: unknown deployment in {u}"
        if day % 7 not in d["windows"]:
            return f"rule 3 s1: day {day} is not in the windows of {dep_id}: {u}"
        if state.frozen(dep_id, day):
            return f"rule 3 s1 (freezes): {dep_id} is frozen on day {day}: {u}"
        if p not in d["runs"]:
            return f"rule 3 s1: {dep_id} does not run {p[0]} {p[1]}: {u}"
        k = vkey(p[0], text)
        if k is None or k not in state.releases.get(p, {}):
            return f"rule 3 s1: not a released version: {u}"
        if not k > vkey(p[0], d["runs"][p]):
            return f"rule 3 s1: not newer than the running {d['runs'][p]}: {u}"
        if p + (k,) in state.yanked:
            return f"rule 3 s1 (yanks): the release is yanked: {u}"
    # ---- rule 3, second sentence ---------------------------------------------------------------
    seen = set()
    for u in ups:
        key = (u["deployment_id"], u["ecosystem"], u["package"])
        if key in seen:
            return f"rule 3 s2: a second upgrade of one deployment and package: {u}"
        seen.add(key)
    taken = slots_of(ups)
    if taken > slots:
        return f"rule 3 s2: the upgrades take {taken} slots, more than {slots}"
    # ---- rule 3, third sentence: each deployment's upgrades together ---------------------------
    moved = {}
    for u in ups:
        moved.setdefault(u["deployment_id"], {})[(u["ecosystem"], u["package"])] = u["version"]
    for dep_id in sorted(moved):
        broken = state.broken_requirement(dep_id, moved[dep_id])
        if broken:
            return f"rule 3 s3: after {dep_id}'s upgrades together, {broken[0]}"
    # ---- rule 4 --------------------------------------------------------------------------------
    if taken < slots:
        found = rule4_witness(state, day, slots, ups, moved, search_limit)
        if found:
            return found
    return None


def rule4_witness(state, day, slots, ups, moved, search_limit):
    """A set of upgrades of one deployment that rule 3 lets be added to the plan together and
    that closes an open exposure; described as the rule-4 break, else None."""
    budget = [search_limit]
    for dep_id, adv_id in state.open:
        if dep_id not in state.deployments or not state.can_plan(dep_id, day):
            continue
        mine = moved.get(dep_id, {})
        if closes(state, dep_id, adv_id, mine):
            continue                                  # the plan already closes it
        p, ranges = state.advisories[adv_id]
        if p in mine or p not in state.deployments[dep_id]["runs"]:
            continue                                  # a second upgrade of p is not allowed
        for k, text in state.candidates(dep_id, p):
            if inside(p[0], text, ranges):
                continue
            got = extend(state, day, slots, ups, dep_id, mine, {p: text}, budget)
            if got == "undecided":
                return (f"rule 4: undecided, the search for {dep_id} {adv_id} passed "
                        f"{search_limit} nodes")
            if got is not None:
                added = ", ".join(f"{q[0]} {q[1]} -> {t}" for q, t in sorted(got.items()))
                return (f"rule 4: {slots_of(ups)} slots taken of {slots}, yet adding "
                        f"{{{added}}} to {dep_id} together is allowed by rule 3 and closes "
                        f"{adv_id}")
    return None


def extend(state, day, slots, ups, dep_id, mine, added, budget):
    """Depth-first: grow `added` until rule 3 holds for plan + added, or no fix remains."""
    budget[0] -= 1
    if budget[0] < 0:
        return "undecided"
    extra = [{"deployment_id": dep_id, "ecosystem": q[0], "package": q[1], "version": t}
             for q, t in added.items()]
    if slots_of(ups + extra) > slots:
        return None                                   # adding upgrades never frees a slot
    broken = state.broken_requirement(dep_id, {**mine, **added})
    if broken is None:
        return added
    other = broken[1]
    if other is None or other in mine or other in added:
        return None                                   # the other end cannot move again
    for _, text in state.candidates(dep_id, other):
        got = extend(state, day, slots, ups, dep_id, mine, {**added, other: text}, budget)
        if got is not None:
            return got
    return None


def main(argv):
    if len(argv) != 3:
        print(__doc__.split("\n\n")[1])
        return 2
    with open(argv[1], encoding="utf-8") as f:
        state = State.from_export(json.load(f))
    with open(argv[2], encoding="utf-8") as f:
        body = json.load(f)
    verdict = check(state, body)
    print("LAWFUL" if verdict is None else "BROKEN " + verdict)
    return 0 if verdict is None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
