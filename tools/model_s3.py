"""Reference model of Exposure, stage 3: the stage-2 model (tools/model_s2.py) with `requires`
on releases, `via` on every exposure, the fleet as it stood at the end of an earlier day
(`as_of`), the takeover of a stage-2 or stage-1 state with its `as_of` floor, and plans under
the third sentence of rule 3 and the new rule 4.

Written by the Spec Tester from spec/stage-3.md, spec/stage-2.md and spec/stage-1.md alone. It
never reads, imports or runs product code. Standard library only. Readings the text leaves open
follow DECISIONS.md (Lead S3 readings 1 to 4 and the accepted group 1 choices).

    model = Model()
    status, body = model.handle("POST", "/releases", token, key, raw_bytes)

Plans follow "A starting policy" of stage 3, word by word; `model.sure` is False when the text
left a choice (several sets with the fewest upgrades), and then only `judge` can speak. `judge`
checks a plan the service made against rules 3 and 4 as stage 3 writes them. Both search sets of
upgrades by trying every one: slow and plain, meant for small fleets.
"""
from __future__ import annotations

import copy
import itertools
import json
import re
import urllib.parse

import model_s1
import model_s2
from model_s1 import Refuse, bad, fields, is_name
from model_s2 import inside, vkey

AS_OF = re.compile("[0-9]{1,9}")     # Lead S3 reading 3: read like `limit`


class Model(model_s2.Model):
    def wipe(self):
        super().wipe()
        self.requires = {}         # (ecosystem, package, order key) -> the list as the request gave it
        self.past = []             # [(day, (deployments, exposures, advisories) at the end of that day)]
        self.floor = 0             # "Upgrades": the lowest `as_of` after a stage-2 or stage-1 import
        self.sure = True           # the last plan was fixed by the starting policy's text
        self.sets = 0              # sets of upgrades the last plan added after a walk that added nothing

    @classmethod
    def from_stage_2(cls, old):
        """ "Upgrades": the state of a stage-2 model. Its releases require nothing, the kept
        answers stay as they were, and `as_of` starts at the highest day of the document."""
        new = cls()
        new.__dict__.update(old.export())
        new.requires, new.past, new.floor, new.sure, new.sets = {}, [], new.day, True, 0
        return new

    @classmethod
    def from_stage_1(cls, old):
        new = super().from_stage_1(old)        # Lead S3 reading 3: the same floor
        new.floor = new.day
        return new

    # ---- one call: the past is kept whenever the highest accepted day rises --------------------
    def route(self, method, target, token, key, raw):
        split = urllib.parse.urlsplit(target)
        parts = [part for part in split.path.split("/") if part != ""]
        pairs = urllib.parse.parse_qsl(split.query, keep_blank_values=True)
        reads_past = method == "GET" and any(name == "as_of" for name, _ in pairs) and (
            split.path in ("/exposures", "/summary") or (len(parts) == 2 and parts[0] == "deployments"))
        if not reads_past:
            day = self.day
            before = (copy.deepcopy(self.deployments), copy.deepcopy(self.exposures),
                      copy.deepcopy(self.advisories)) if method == "POST" else None
            answer = super().route(method, target, token, key, raw)
            if self.day > day:                           # the state before stood from `day` to the day before
                self.past.append((day, before))
            return answer
        given = [value for name, value in pairs if name == "as_of"]
        good = (len(given) == 1 and AS_OF.fullmatch(given[0]) is not None
                and self.floor <= int(given[0]) <= self.day)
        plain = split.path + "?" + urllib.parse.urlencode([pair for pair in pairs if pair[0] != "as_of"])
        try:
            answer = super().route(method, plain, token, key, raw)     # 401, 403, the path's 404, the other 422s
        except Refuse as no:
            if no.status == 404 and split.path == "/exposures" and not good:
                raise bad()                              # Lead S3 reading 3: 422 before the query's 404
            raise
        if not good:
            raise bad()
        as_of = int(given[0])
        if as_of == self.day:
            return answer
        state = [kept for day, kept in self.past if day <= as_of][-1]
        now = (self.deployments, self.exposures, self.advisories, self.day)
        self.deployments, self.exposures, self.advisories = copy.deepcopy(state)
        self.day = as_of                                 # `overdue`, the summary's day and the weights
        try:
            return super().route(method, plain, token, key, raw)
        finally:
            self.deployments, self.exposures, self.advisories, self.day = now

    # ---- requirements ------------------------------------------------------------------------------
    @staticmethod
    def check_releases(body):
        if not isinstance(body, dict) or "requires" not in body:
            return model_s2.Model.check_releases(body)
        model_s2.Model.check_releases({name: value for name, value in body.items() if name != "requires"})
        ecosystem, requires, seen = body.get("ecosystem", "plain"), body["requires"], set()
        if not isinstance(requires, list) or len(requires) > 10:
            raise bad()                                  # "a list of up to 10 requirements"
        for one in requires:
            package, span = fields(one, "package", "range")
            introduced, fixed = fields(span, "introduced", "fixed")
            if not is_name(package) or package == body["package"] or package in seen:
                raise bad()                              # another package, at most once per release
            seen.add(package)
            for bound in (introduced, fixed):
                if bound is not None and vkey(ecosystem, bound) is None:
                    raise bad()
            if introduced is not None and fixed is not None \
                    and not vkey(ecosystem, introduced) < vkey(ecosystem, fixed):
                raise bad()                              # "Ranges are as in §3, in the ecosystem's order"

    def do_releases(self, body, parts):
        status, answer = super().do_releases(body, parts)
        package, key = self.named(body)
        self.requires[package + (key,)] = copy.deepcopy(body.get("requires", []))
        answer["release"]["requires"] = copy.deepcopy(body.get("requires", []))
        return status, answer

    def needs(self, package, text):
        """The requirements of the release of that version of the package."""
        return self.requires.get(package + (vkey(package[0], text),), [])

    # ---- top-level packages and `via` ----------------------------------------------------------------
    def via(self, deployment_id, package):
        runs = self.deployments[deployment_id]["packages"]
        mine = [other for other in runs if other[0] == package[0]]
        asks = {one: {(one[0], need["package"]) for need in self.needs(one, runs[one])} & set(mine)
                for one in mine}                         # requirements between packages the deployment runs
        top = [one for one in mine if not any(one in asks[other] for other in mine if other != one)]
        found = []
        for start in top:
            reached, edge = {start}, [start]
            while edge:
                for step in asks[edge.pop()]:
                    if step not in reached:
                        reached.add(step)
                        edge.append(step)
            if package in reached:
                found.append(start[1])
        return sorted(found)                             # "in package order, without repeats"

    def exposure(self, pair):
        row = super().exposure(pair)
        row["via"] = self.via(pair[0], self.package_of(pair[1]))
        return row

    # ---- plans: rule 3's third sentence ------------------------------------------------------------
    def broken(self, deployment_id, moved):
        """`moved`: {package: version text} carried out together on the deployment. True when a
        requirement of an upgraded package, or one on an upgraded package, then does not hold."""
        runs = dict(self.deployments[deployment_id]["packages"])
        runs.update(moved)
        for package, text in runs.items():
            for need in self.needs(package, text):
                other = (package[0], need["package"])
                if package in moved or other in moved:
                    version = runs.get(other)            # Lead S3 reading 1: not run, does not hold
                    if version is None or not inside(package[0], version, [need["range"]]):
                        return True
        return False

    def newer(self, deployment_id, package):
        runs = vkey(package[0], self.deployments[deployment_id]["packages"][package])
        return [text for key, text in sorted(self.releases.get(package, {}).items())
                if key > runs and package + (key,) not in self.yanked]

    @staticmethod
    def moves(deployment_id, upgrades):
        return {(u["ecosystem"], u["package"]): u["version"] for u in upgrades
                if u["deployment_id"] == deployment_id}

    def fits(self, upgrades, extra, slots):
        """Rule 3 allows `extra` (upgrades of one deployment) to be added to the plan together."""
        deployment_id = extra[0]["deployment_id"]
        return (self.slots_of(upgrades + extra) <= slots
                and not self.broken(deployment_id, self.moves(deployment_id, upgrades + extra)))

    def sets_for(self, pair, upgrades, slots):
        """Every set of upgrades of the pair's deployment with the fewest upgrades that rule 3
        allows to be added to the plan together and that closes the pair; [] when there is none.
        Only packages of the exposure's ecosystem can matter: a requirement stays inside one."""
        package = self.package_of(pair[1])
        planned = self.moves(pair[0], upgrades)
        if package in planned:
            return []                                    # at most one upgrade per deployment and package
        others = sorted(other for other in self.deployments[pair[0]]["packages"]
                        if other[0] == package[0] and other != package and other not in planned)
        for size in range(len(others) + 1):
            found = []
            for group in itertools.combinations(others, size):
                choices = [self.closing(pair)] + [self.newer(pair[0], other) for other in group]
                for texts in itertools.product(*choices):
                    extra = [{"deployment_id": pair[0], "ecosystem": one[0], "package": one[1], "version": text}
                             for one, text in zip((package,) + group, texts)]
                    if self.fits(upgrades, extra, slots):
                        found.append(extra)
            if found:
                return found
        return []

    def baseline(self, day, slots):
        """Stage 1 §14 as stage 2 and then stage 3 "A starting policy" rewrite it."""
        listed = [pair for pair in self.exposures if self.open_to_plan(pair, day)]
        listed.sort(key=lambda pair: (-self.weight(pair, day), pair[0], pair[1]))
        upgrades, self.sure, self.sets = [], True, 0
        while True:
            added = False
            for pair in listed:                          # a walk
                package = self.package_of(pair[1])
                if package in self.moves(pair[0], upgrades):
                    continue
                for text in self.closing(pair):          # the oldest that closes and that rule 3 allows
                    upgrade = {"deployment_id": pair[0], "ecosystem": package[0], "package": package[1],
                               "version": text}
                    if self.fits(upgrades, [upgrade], slots):
                        upgrades.append(upgrade)
                        added = True
                        break
            if added:
                continue                                 # "When a walk adds an upgrade, walk the list again."
            for pair in listed:                          # "When a walk adds nothing, take the first exposure ..."
                found = self.sets_for(pair, upgrades, slots)
                if found:
                    if len(found) > 1:
                        self.sure = False                # the text names no order among the fewest
                    upgrades += found[0]
                    self.sets += 1
                    break
            else:
                return upgrades                          # "Stop when there is none."

    def judge(self, plan_body, day, slots):
        """Rules 3 and 4 of §1 as stage 3 writes them, for a plan the service made on this state
        (checked before the model makes its own plan for the day). Empty: lawful."""
        wrong = [line for line in super().judge(plan_body, day, slots) if not line.startswith("rule 4")]
        if wrong:
            return wrong
        upgrades = plan_body["plan"]["upgrades"]
        for deployment_id in sorted({u["deployment_id"] for u in upgrades}):
            if self.broken(deployment_id, self.moves(deployment_id, upgrades)):
                wrong.append(f"rule 3: after the upgrades of {deployment_id} a requirement of or on an "
                             f"upgraded package does not hold: {self.moves(deployment_id, upgrades)}")
        taken = self.slots_of(upgrades)
        if not wrong and taken < slots:
            for pair in sorted(self.exposures):
                if day % 7 in self.deployments[pair[0]]["windows"] and not self.frozen(pair[0], day):
                    found = self.sets_for(pair, upgrades, slots)
                    if found:
                        wrong.append(f"rule 4: {taken} slots taken of {slots}, yet on {pair[0]} the set "
                                     f"{found[0]} could be added and would close {pair[1]}")
                        break
        return wrong


def self_check():
    """Worked by hand from the stage-3 text: its example of "Plans", `via`, and the past."""
    model_s2.self_check()
    model, count = Model(), [0]

    def send(method, path, token, body=None):
        count[0] += 1
        raw = None if body is None else json.dumps(body).encode()
        return model.handle(method, path, token, f"k{count[0]}", raw)

    def need(package, introduced, fixed):
        return {"package": package, "range": {"introduced": introduced, "fixed": fixed}}

    def up(package, version, deployment_id="d1"):
        return {"deployment_id": deployment_id, "ecosystem": "wren", "package": package, "version": version}

    def as_set(upgrades):
        return sorted(upgrades, key=lambda u: (u["deployment_id"], u["package"], u["version"]))

    fleet = {"teams": [{"team_id": "t1", "token": "T"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                              "windows": [0, 1, 2, 3, 4, 5, 6]}],
             "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
    assert send("POST", "/_test/reset", None, fleet) == (204, None)
    below, from_11 = [need("libz", None, "1.1.0")], [need("libz", "1.1.0", None)]
    for package, version, requires in (("libz", "1.0.0", None), ("libz", "1.1.0", None), ("libz", "2.0.0", []),
                                       ("api", "1.0.0", below), ("worker", "1.0.0", below),
                                       ("api", "2.0.0", from_11),
                                       ("worker", "2.0.0", [need("libz", "1.1.0", "2.0.0")])):
        body = {"ecosystem": "wren", "package": package, "version": version, "day": 0}
        if requires is not None:
            body["requires"] = requires
        assert send("POST", "/releases", "F", body) == (
            201, {"release": dict(body, requires=requires or [])}), body
    for requires in ([need("app", None, None)], [need("libz", None, None)] * 2, None, [need("libz", "2.0.0", "1.0.0")],
                     [need("l" + str(n), None, None) for n in range(11)],
                     [dict(need("libz", None, None), ecosystem="wren")]):
        assert send("POST", "/releases", "F", {"ecosystem": "wren", "package": "app", "version": "1.0.0",
                                               "day": 0, "requires": requires})[0] == 422, requires
    assert send("POST", "/yanks", "F", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 0,
                                        "requires": []})[0] == 422
    assert send("POST", "/advisories", "F", {"advisory_id": "L1", "ecosystem": "wren", "package": "libz",
                                             "severity": 75, "likelihood": 100, "day": 1,
                                             "ranges": [{"introduced": None, "fixed": "1.1.0"}]})[0] == 201
    runs = [{"ecosystem": "wren", "package": name, "version": "1.0.0"} for name in ("libz", "api", "worker")]
    assert send("POST", "/deployments/d1/scans", "S", {"day": 2, "packages": runs})[0] == 200
    row = {"deployment_id": "d1", "advisory_id": "L1", "ecosystem": "wren", "package": "libz",
           "version": "1.0.0", "via": ["api", "worker"], "opened_day": 2, "fix_by": 32,
           "exploited": False, "overdue": False}
    assert send("GET", "/exposures", "O") == (200, {"exposures": [row], "has_more": False})
    assert send("GET", "/exposures?as_of=2", "T") == (200, {"exposures": [row], "has_more": False})
    assert send("GET", "/exposures?as_of=1", "O") == (200, {"exposures": [], "has_more": False})
    assert send("GET", "/summary", "O")[1] == {"day": 2, "open_exposures": 1, "overdue": 0,
                                               "exploited_open": 0, "risk": 225}
    assert send("GET", "/summary?as_of=0", "O")[1] == {"day": 0, "open_exposures": 0, "overdue": 0,
                                                       "exploited_open": 0, "risk": 0}
    for text in ("3", "-1", "", "1.0", "x"):
        assert send("GET", "/summary?as_of=" + text, "O")[0] == 422, text
        assert send("GET", "/exposures?as_of=" + text + "&deployment_id=nope", "O")[0] == 422, text
        assert send("GET", "/deployments/d1?as_of=" + text, "O")[0] == 422, text
    assert send("GET", "/exposures?as_of=1&deployment_id=nope", "O")[0] == 404
    assert send("GET", "/deployments/nope?as_of=9", "O")[0] == 404
    assert send("GET", "/exposures?limit=0&as_of=1", "O")[0] == 422
    then = send("GET", "/deployments/d1?as_of=1", "O")[1]["deployment"]
    assert (then["packages"], then["last_scan_day"]) == ([], None), then
    assert send("GET", "/deployments/d1?as_of=2", "T")[1]["deployment"]["last_scan_day"] == 2
    # the example of "Plans": two slots leave it open, three slots take the three upgrades
    assert model.judge({"plan": {"day": 3, "slots": 2, "upgrades": []}}, 3, 2) == []
    assert "rule 4" in model.judge({"plan": {"day": 3, "slots": 3, "upgrades": []}}, 3, 3)[0]
    assert "rule 3" in model.judge({"plan": {"day": 3, "slots": 3, "upgrades": [up("libz", "1.1.0")]}}, 3, 3)[0]
    assert "rule 3" in model.judge({"plan": {"day": 3, "slots": 3, "upgrades": [
        up("libz", "2.0.0"), up("api", "2.0.0"), up("worker", "2.0.0")]}}, 3, 3)[0]
    triple = as_set([up("libz", "1.1.0"), up("api", "2.0.0"), up("worker", "2.0.0")])
    assert model.judge({"plan": {"day": 3, "slots": 3, "upgrades": triple}}, 3, 3) == []
    assert send("POST", "/plans", "O", {"day": 3, "slots": 2})[1]["plan"]["upgrades"] == [] and model.sure
    assert as_set(send("POST", "/plans", "O", {"day": 4, "slots": 3})[1]["plan"]["upgrades"]) == triple
    assert model.sure
    assert send("POST", "/advisories/L1/exploited", "F", {"day": 40})[0] == 200
    for as_of, overdue, flagged, risk in ((32, 0, 0, 225), (33, 1, 0, 1125), (39, 1, 0, 1125), (40, 1, 1, 11250)):
        assert send("GET", f"/summary?as_of={as_of}", "O")[1] == {
            "day": as_of, "open_exposures": 1, "overdue": overdue, "exploited_open": flagged, "risk": risk}, as_of
    assert send("GET", "/exposures?as_of=39", "O")[1]["exposures"] == [dict(row, overdue=True)]
    assert send("GET", "/exposures?as_of=40", "O")[1]["exposures"] == [dict(row, overdue=True, exploited=True)]
    # a cycle has no top-level package; a top-level package is its own `via`
    for package, other in (("a", "b"), ("b", "a")):
        assert send("POST", "/releases", "F", {"ecosystem": "wren", "package": package, "version": "1.0.0",
                                               "day": 40, "requires": [need(other, None, None)]})[0] == 201
    assert send("POST", "/advisories", "F", {"advisory_id": "B1", "ecosystem": "wren", "package": "b",
                                             "severity": 50, "likelihood": 1, "day": 40,
                                             "ranges": [{"introduced": None, "fixed": None}]})[0] == 201
    cycle = [{"ecosystem": "wren", "package": name, "version": "1.0.0"} for name in ("a", "b", "libz")]
    assert send("POST", "/deployments/d1/scans", "S", {"day": 41, "packages": cycle})[0] == 200
    assert [(one["advisory_id"], one["via"]) for one in send("GET", "/exposures", "O")[1]["exposures"]] == [
        ("B1", []), ("L1", ["libz"])]
    assert send("GET", "/exposures?as_of=40", "O")[1]["exposures"][0]["via"] == ["api", "worker"]
    # a stage-2 state: no requirements, the answers as they were, the floor
    old = model_s2.Model()
    assert old.handle("POST", "/_test/reset", None, None, json.dumps(fleet).encode()) == (204, None)
    release = b'{"ecosystem": "heron", "package": "libz", "version": "1.0", "day": 5}'
    first = old.handle("POST", "/releases", "F", "r1", release)
    new = Model.from_stage_2(old)
    assert new.handle("POST", "/releases", "F", "r1", release) == first and "requires" not in first[1]["release"]
    assert new.handle("GET", "/summary?as_of=4", "O")[0] == 422
    assert new.handle("GET", "/summary?as_of=5", "O")[0] == 200
    assert new.handle("POST", "/releases", "F", "r2", release.replace(b"1.0", b"2.0").replace(b"5}", b"7}"))[1][
        "release"]["requires"] == []
    assert [new.handle("GET", f"/summary?as_of={day}", "O")[0] for day in (4, 5, 6, 7, 8)] == [422, 200, 200, 200, 422]
    print("model self-check ok (stage 3)")


if __name__ == "__main__":
    self_check()
