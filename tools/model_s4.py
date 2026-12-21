"""Reference model of Exposure, stage 4: the stage-3 model (tools/model_s3.py) with amendments
and withdrawals, flags with `since`, exposures restated by moment, late scans, `known` with
`as_of`, acceptances, and plans that leave accepted exposures out.

Written by the Spec Tester from spec/stage-4.md and spec/stage-1.md to stage-3.md alone. It
never reads, imports or runs product code. Standard library only. Readings the text leaves open
follow DECISIONS.md (R4-a to R4-g and the order of a flag refused for two reasons).

    model = Model()
    status, body = model.handle("POST", "/advisories/A1/amendments", token, key, raw_bytes)

How it works, plainly and slowly: every accepted request that can change an exposure (a scan,
a change, a publication, an amendment, a withdrawal, a flag, an acceptance) is kept in `log`
with its `day` and its number of acceptance. Nothing else about exposures is kept. Whenever a
state is needed, `view` walks the log again in the order of the text ("Requests are ordered by
`day`, and requests with the same `day` by the order the service accepted them") and finds
what each deployment runs, what each advisory covers and which exposures run, at the end of a
day (`as_of`) and from a part of the log (`known`). The state "now" is the walk over all of it.

"Upgrades": `Model.from_stage_3(old)` goes on from the state of a stage-3 model (and
`from_stage_2`, `from_stage_1` through the stage-3 model, as a stage-3 service would have taken
them): the walk then starts from that state on the document's highest day, a day before it is
read from the stage-3 past as it stood, a scan dated before it is stale and `known` starts there.
"""
from __future__ import annotations

import copy
import json
import urllib.parse

import model_s3
from model_s1 import Refuse, bad, fields, fix_days, is_id, is_int, missing
from model_s2 import inside, vkey
from model_s3 import AS_OF

LATE = 14                              # "A scan's `day` may be up to 14 lower than the highest accepted `day`."
ROUTES = {
    ("POST", "releases", 1, ""): ("releases", ("feed",)),
    ("POST", "advisories", 1, ""): ("advisories", ("feed",)),
    ("POST", "advisories", 3, "exploited"): ("exploited", ("feed",)),
    ("POST", "advisories", 3, "amendments"): ("amendments", ("feed",)),
    ("POST", "advisories", 3, "withdrawal"): ("withdrawal", ("feed",)),
    ("GET", "advisories", 2, ""): ("advisory", ("ops",)),
    ("POST", "deployments", 3, "scans"): ("scans", ("scanner",)),
    ("GET", "deployments", 2, ""): ("deployment", ("ops", "team")),
    ("POST", "deployments", 3, "changes"): ("changes", ("ops",)),
    ("POST", "tokens", 1, ""): ("tokens", ("ops",)),
    ("GET", "exposures", 1, ""): ("listing", ("ops", "team")),
    ("POST", "plans", 1, ""): ("plans", ("ops",)),
    ("GET", "summary", 1, ""): ("summary", ("ops",)),
    ("POST", "yanks", 1, ""): ("yanks", ("feed",)),
    ("POST", "freezes", 1, ""): ("freezes", ("ops", "team")),
    ("POST", "acceptances", 1, ""): ("acceptances", ("ops", "team")),
}


def check_ranges(ecosystem, ranges):
    """§7 "`ranges` holds 1 to 10 ranges", each as in §3, in the advisory's ecosystem."""
    if not isinstance(ranges, list) or not 1 <= len(ranges) <= 10:
        raise bad()
    for one in ranges:
        introduced, fixed = fields(one, "introduced", "fixed")
        for bound in (introduced, fixed):
            if bound is not None and vkey(ecosystem, bound) is None:
                raise bad()
        if introduced is not None and fixed is not None \
                and not vkey(ecosystem, introduced) < vkey(ecosystem, fixed):
            raise bad()


class Model(model_s3.Model):
    def wipe(self):
        super().wipe()
        self.fleet = {}            # the deployments as the reset left them: nothing scanned, nothing changed
        self.log = []              # (number of acceptance, day, kind, what it carries), as accepted
        self.days = []             # the `day` of every accepted request, in the order of acceptance
        self.accepts = []          # (deployment_id, advisory_id, from, until) of the state at hand
        self.number = 0            # the number of acceptance the request at hand would get
        self.start = 0             # "Upgrades": the highest `day` an imported stage-3 document records
        self.old_advisories = {}   # the advisories of that document
        self.old_opened = {}       # (deployment_id, advisory_id) -> opened_day of its open exposures

    # ---- "Upgrades" ----------------------------------------------------------------------------------
    @classmethod
    def from_stage_3(cls, old):
        """ "Its advisories were never amended or withdrawn, there are no acceptances, and the
        quarter continues from where the export left it. A response completed before the export
        is repeated exactly as it was." The kept answers stay as they were."""
        new = cls()
        new.__dict__.update(old.export())
        for advisory in new.advisories.values():
            advisory.update(amended_day=None, withdrawn_day=None)
        new.fleet, new.old_advisories = copy.deepcopy(new.deployments), copy.deepcopy(new.advisories)
        new.old_opened = {pair: kept["opened_day"] for pair, kept in new.exposures.items()}
        new.start, new.log, new.days, new.accepts, new.number = new.day, [], [], [], 0
        return new

    @classmethod
    def from_stage_2(cls, old):
        return cls.from_stage_3(model_s3.Model.from_stage_2(old))

    @classmethod
    def from_stage_1(cls, old):
        return cls.from_stage_3(model_s3.Model.from_stage_1(old))

    def reset(self, raw):
        answer = super().reset(raw)
        if answer[0] == 204:
            self.fleet = copy.deepcopy(self.deployments)
        return answer

    # ---- one call --------------------------------------------------------------------------------
    def route(self, method, target, token, key, raw):
        split = urllib.parse.urlsplit(target)
        parts = [part for part in split.path.split("/") if part != ""]
        pairs = urllib.parse.parse_qsl(split.query, keep_blank_values=True)
        names = {name for name, _ in pairs}
        both = split.path in ("/exposures", "/summary")      # "also accept `known` together with `as_of`"
        reads_past = method == "GET" and (
            (both and names & {"as_of", "known"})
            or (len(parts) == 2 and parts[0] == "deployments" and "as_of" in names))
        if not reads_past:
            return self.plain(method, target, token, key, raw)
        as_of = [value for name, value in pairs if name == "as_of"]
        known = [value for name, value in pairs if name == "known"] if both else []
        good = (len(as_of) == 1 and AS_OF.fullmatch(as_of[0]) is not None
                and self.floor <= int(as_of[0]) <= self.day)
        if good and known:                                   # "a day from `as_of` up to the highest accepted `day`"
            good = (len(known) == 1 and AS_OF.fullmatch(known[0]) is not None
                    and max(int(as_of[0]), self.start) <= int(known[0]) <= self.day)
            # "Upgrades": "`known` must also be at least that day; earlier is `422`"
        taken = ("as_of", "known") if both else ("as_of",)
        rest = split.path + "?" + urllib.parse.urlencode([pair for pair in pairs if pair[0] not in taken])
        try:
            self.plain(method, rest, token, key, raw)        # 401, 403, the path's 404, the other 422s
        except Refuse as no:
            if no.status == 404 and split.path == "/exposures" and not good:
                raise bad()                                  # Lead S3 reading 3: 422 before the query's 404
            raise
        if not good:
            raise bad()
        cut = None
        if known:                                            # "before it first accepted a request with a
            cut = next((number for number, day in enumerate(self.days)       # `day` greater than `known`"
                        if day > int(known[0])), None)
        now = (self.deployments, self.exposures, self.advisories, self.accepts, self.day)
        self.deployments, self.exposures, self.advisories, self.accepts = self.view(int(as_of[0]), cut)
        self.day = int(as_of[0])                             # the day read
        try:
            return self.plain(method, rest, token, key, raw)
        finally:
            self.deployments, self.exposures, self.advisories, self.accepts, self.day = now

    def plain(self, method, target, token, key, raw):
        """§4's order of checks, as in stage 2, with the three new POSTs and the late scan."""
        split = urllib.parse.urlsplit(target)
        parts = [part for part in split.path.split("/") if part != ""]
        query = urllib.parse.parse_qs(split.query, keep_blank_values=True)
        if split.path == "/health" and method == "GET":
            return 200, {"status": "ok"}
        if split.path == "/_test/reset" and method == "POST":
            return self.reset(raw)
        if split.path.startswith("/_test/"):
            raise missing()
        shape = (method, parts[0] if parts else "", len(parts), parts[2] if len(parts) == 3 else "")
        caller = self.tokens.get(token) if isinstance(token, str) else None
        if caller is None:
            raise Refuse(401, "unauthenticated")
        if shape not in ROUTES:
            raise missing()
        name, allowed = ROUTES[shape]
        kind = "team" if isinstance(caller, tuple) else caller
        if kind not in allowed:
            raise Refuse(403, "forbidden")
        if name in ("exploited", "amendments", "withdrawal", "advisory") and parts[1] not in self.advisories:
            raise missing()
        if name in ("scans", "deployment", "changes"):
            found = self.deployments.get(parts[1])
            if found is None or (kind == "team" and found["team_id"] != caller[1]):
                raise missing()
        if name == "advisory":
            return 200, {"advisory": copy.deepcopy(self.advisories[parts[1]])}
        if name == "deployment":
            return 200, {"deployment": self.record(parts[1])}
        if name == "listing":
            return self.listing(caller, kind, query)
        if name == "summary":
            return 200, self.summary()
        body = self.parse(raw)
        if name == "amendments":                             # "each as in §7": in the advisory's ecosystem
            self.check_amendments(body, self.advisories[parts[1]]["ecosystem"])
        else:
            getattr(self, "check_" + name)(body)
        if not isinstance(key, str) or not 1 <= len(key) <= 200:
            raise bad()
        where = (repr(caller), key)
        if where in self.keys:
            path, first, status, answer = self.keys[where]
            if path == split.path and first == body:
                self.repeated = True
                return status, copy.deepcopy(answer)
            raise Refuse(409, "idempotency_key_reuse")
        self.caller, self.kind, self.number = caller, kind, len(self.days)
        try:
            if body["day"] < (max(self.day - LATE, self.start) if name == "scans" else self.day):
                raise Refuse(409, "stale_time")              # "Every other request keeps §3's rule."; "Upgrades":
                # "a scan dated before the highest `day` the document records is `409 stale_time`"
            status, answer = getattr(self, "do_" + name)(body, parts)
        except Refuse as no:
            status, answer = no.status, {"error": {"code": no.code, "message": no.code}}
        else:
            self.day = max(self.day, body["day"])            # a late scan leaves the highest day where it is
            self.days.append(body["day"])
        self.keys[where] = (split.path, copy.deepcopy(body), status, copy.deepcopy(answer))
        return status, answer

    # ---- bodies ------------------------------------------------------------------------------------
    @staticmethod
    def check_exploited(body):
        if not isinstance(body, dict) or not {"day"} <= set(body) <= {"day", "since"}:
            raise bad()
        if not is_int(body["day"], 0):
            raise bad()
        if "since" in body and not is_int(body["since"], 0, body["day"]):
            raise bad()                                      # "an integer from 0 to the flag's `day`"; R4-f: not null

    @staticmethod
    def check_amendments(body, ecosystem):
        if (not isinstance(body, dict) or not {"day"} <= set(body) <= {"day", "ranges", "severity"}
                or len(body) < 2 or not is_int(body["day"], 0)):
            raise bad()                                      # "`day` and at least one of `ranges` and `severity`"
        if "severity" in body and not is_int(body["severity"], 0, 100):
            raise bad()
        if "ranges" in body:
            check_ranges(ecosystem, body["ranges"])

    @staticmethod
    def check_withdrawal(body):
        (day,) = fields(body, "day")                         # "A withdrawal carries `day` only."
        if not is_int(day, 0):
            raise bad()

    @staticmethod
    def check_acceptances(body):
        deployment_id, advisory_id, until, day = fields(body, "deployment_id", "advisory_id", "until", "day")
        if not (is_id(deployment_id) and is_id(advisory_id) and is_int(day, 0) and is_int(until, day)):
            raise bad()                                      # "`until` is a day, at least `day`."

    # ---- what a request changes: a line in the log, and the state now walked again ----------------
    def keep(self, body, kind, **carried):
        self.log.append((self.number, body["day"], kind, copy.deepcopy(carried)))
        self.deployments, self.exposures, self.advisories, self.accepts = self.view()

    def do_advisories(self, body, parts):
        if body["advisory_id"] in self.advisories:
            raise Refuse(409, "already_exists")              # a withdrawn advisory stays known
        self.keep(body, "publish", advisory={
            "advisory_id": body["advisory_id"], "ecosystem": body.get("ecosystem", "plain"),
            "package": body["package"], "ranges": body["ranges"], "severity": body["severity"],
            "likelihood": body["likelihood"], "published_day": body["day"], "exploited_day": None,
            "amended_day": None, "withdrawn_day": None})
        return 201, {"advisory": copy.deepcopy(self.advisories[body["advisory_id"]])}

    def refuse_withdrawn(self, advisory_id):
        if self.advisories[advisory_id]["withdrawn_day"] is not None:
            raise Refuse(409, "withdrawn")                   # "Amending, withdrawing or flagging (§7) a withdrawn advisory"

    def do_amendments(self, body, parts):
        self.refuse_withdrawn(parts[1])
        self.keep(body, "amend", advisory_id=parts[1],
                  new={name: body[name] for name in ("ranges", "severity") if name in body})
        return 200, {"advisory": copy.deepcopy(self.advisories[parts[1]])}

    def do_withdrawal(self, body, parts):
        self.refuse_withdrawn(parts[1])
        self.keep(body, "withdraw", advisory_id=parts[1])
        return 200, {"advisory": copy.deepcopy(self.advisories[parts[1]])}

    def do_exploited(self, body, parts):
        advisory = self.advisories[parts[1]]
        self.refuse_withdrawn(parts[1])                      # the Lead's order: withdrawn,
        if advisory["exploited_day"] is not None:
            raise Refuse(409, "already_exploited")           # then already_exploited,
        if body.get("since", body["day"]) < advisory["published_day"]:
            raise Refuse(409, "before_publication")          # then before_publication
        self.keep(body, "flag", advisory_id=parts[1], exploited_day=body.get("since", body["day"]))
        return 200, {"advisory": copy.deepcopy(self.advisories[parts[1]])}

    def do_scans(self, body, parts):
        for one in body["packages"]:
            package, key = self.named(one)
            if key not in self.releases.get(package, ()):
                raise Refuse(409, "unknown_release")
        self.keep(body, "scan", deployment_id=parts[1],
                  packages={self.named(one)[0]: one["version"] for one in body["packages"]})
        return 200, {"deployment": self.record(parts[1])}    # R4-a: the deployment as it is now

    def do_changes(self, body, parts):
        self.keep(body, "change", deployment_id=parts[1],
                  new={name: body[name] for name in ("criticality", "windows") if name in body})
        return 200, {"deployment": self.record(parts[1])}

    def do_acceptances(self, body, parts):
        found = self.deployments.get(body["deployment_id"])  # R4-c: as for a freeze
        if found is None or (self.kind == "team" and found["team_id"] != self.caller[1]):
            raise missing()
        if (body["deployment_id"], body["advisory_id"]) not in self.exposures:
            raise Refuse(409, "not_exposed")                 # no open exposure, "including an unknown one"
        self.keep(body, "accept", pair=(body["deployment_id"], body["advisory_id"]), until=body["until"])
        return 201, {"acceptance": {"deployment_id": body["deployment_id"], "advisory_id": body["advisory_id"],
                                    "from": body["day"], "until": body["until"]}}

    # ---- "Exposures over time": the walk -------------------------------------------------------------
    def view(self, as_of=None, cut=None):
        """(deployments, exposures, advisories, acceptances) at the end of day `as_of` (None: after
        every request), from the requests accepted before number `cut` (None: all of them)."""
        lines = [line for line in self.log if cut is None or line[0] < cut]
        timed = sorted((line for line in lines if as_of is None or line[1] <= as_of),
                       key=lambda line: line[1])             # by day; the sort keeps the order of acceptance
        deployments, advisories = copy.deepcopy(self.fleet), copy.deepcopy(self.old_advisories)
        opened, accepts, exposures = dict(self.old_opened), [], None
        if as_of is not None and as_of < self.start:         # "Upgrades": a day of the stage-3 document,
            timed = []                                       # as its past stood (every later `day` is higher)
            deployments, exposures, advisories = copy.deepcopy(
                [kept for day, kept in self.past if day <= as_of][-1])
            for advisory in advisories.values():
                advisory.update(amended_day=None, withdrawn_day=None)
        for number, day, kind, carried in timed:
            if kind == "scan":                               # "what its last scan up to that moment reported"
                record = deployments[carried["deployment_id"]]
                record["packages"] = dict(carried["packages"])
                record["last_scan_day"] = day                # the walk is by day: the highest so far
                touched = [(carried["deployment_id"], advisory_id) for advisory_id in advisories]
            elif kind == "change":
                record = deployments[carried["deployment_id"]]
                for name, value in carried["new"].items():
                    record[name] = copy.deepcopy(value)
                touched = []
            elif kind in ("publish", "amend", "withdraw"):
                if kind == "publish":
                    advisory_id = carried["advisory"]["advisory_id"]
                    advisories[advisory_id] = copy.deepcopy(carried["advisory"])
                elif kind == "amend":                        # "the `ranges` and `severity` of its last amendment"
                    advisory_id = carried["advisory_id"]
                    advisories[advisory_id].update(copy.deepcopy(carried["new"]))
                    advisories[advisory_id]["amended_day"] = day
                else:                                        # "It covers nothing ... after its withdrawal."
                    advisory_id = carried["advisory_id"]
                    advisories[advisory_id]["withdrawn_day"] = day
                touched = [(deployment_id, advisory_id) for deployment_id in deployments]
            else:
                continue                                     # flags and acceptances: below
            for pair in touched:                             # rule 2 at this moment
                advisory = advisories[pair[1]]
                version = deployments[pair[0]]["packages"].get((advisory["ecosystem"], advisory["package"]))
                if (advisory["withdrawn_day"] is None and version is not None
                        and inside(advisory["ecosystem"], version, advisory["ranges"])):
                    opened.setdefault(pair, day)             # "Its `opened_day` is the day of its first moment."
                else:
                    opened.pop(pair, None)                   # it stops; holding again is a new exposure (§9)
        for number, day, kind, carried in lines:             # known, whatever the day read
            if kind == "flag" and carried["advisory_id"] in advisories:
                advisories[carried["advisory_id"]]["exploited_day"] = carried["exploited_day"]
            elif kind == "accept":
                accepts.append(carried["pair"] + (day, carried["until"]))
        if exposures is None:
            exposures = {pair: {"opened_day": day,           # rule 5: the severity on the day read
                                "fix_by": day + fix_days(advisories[pair[1]]["severity"])}
                         for pair, day in opened.items()}
        return deployments, exposures, advisories, accepts

    # ---- records -----------------------------------------------------------------------------------
    def accepted_until(self, pair, day):
        """ "the highest `until` among the acceptances covering the day read, or `null`" """
        covering = [until for deployment_id, advisory_id, start, until in self.accepts
                    if (deployment_id, advisory_id) == pair and start <= day <= until]
        return max(covering) if covering else None

    def flagged(self, pair, day):
        exploited_day = self.advisories[pair[1]]["exploited_day"]
        return exploited_day is not None and exploited_day <= day

    def exposure(self, pair):
        row = super().exposure(pair)
        row["accepted_until"] = self.accepted_until(pair, self.day)
        row["exploited"] = self.flagged(pair, self.day)      # "whether the advisory's exploited_day is at most as_of"
        row["overdue"] = row["accepted_until"] is None and self.day > row["fix_by"]
        return row

    def weight(self, pair, day):
        if self.accepted_until(pair, day) is not None:
            return 0                                         # "On a day it is accepted ... its weight (§11) is 0."
        return super().weight(pair, day)

    def summary(self):
        pairs = list(self.exposures)
        return {"day": self.day, "open_exposures": len(pairs),
                "overdue": sum(1 for pair in pairs if self.accepted_until(pair, self.day) is None
                               and self.day > self.exposures[pair]["fix_by"]),
                "exploited_open": sum(1 for pair in pairs if self.flagged(pair, self.day)),
                "risk": sum(self.weight(pair, self.day) for pair in pairs)}

    # ---- plans: the exposures accepted on the plan's day are left out ---------------------------------
    def unaccepted(self, day):
        return {pair: kept for pair, kept in self.exposures.items()
                if self.accepted_until(pair, day) is None}

    def baseline(self, day, slots):
        """ "The policy of stage 3 applies, with every open exposure accepted on the plan's day
        left off the list." """
        every, self.exposures = self.exposures, self.unaccepted(day)
        try:
            return super().baseline(day, slots)
        finally:
            self.exposures = every

    def judge(self, plan_body, day, slots):
        """Stage 3's rules 3 and 4; "Rule 4 does not count an exposure accepted on the plan's day." """
        every, self.exposures = self.exposures, self.unaccepted(day)
        try:
            return super().judge(plan_body, day, slots)
        finally:
            self.exposures = every


def self_check():
    """Worked by hand from the stage-4 text: timeline V of RULES.md and the refusals."""
    model_s3.self_check()
    model, count = Model(), [0]

    def send(method, path, token, body=None, key=None):
        count[0] += 1
        raw = None if body is None else json.dumps(body).encode()
        return model.handle(method, path, token, key or f"k{count[0]}", raw)

    def libz(version):
        return [{"ecosystem": "wren", "package": "libz", "version": version}]

    def row(deployment_id, version, opened_day, fix_by, exploited=False, overdue=False, accepted_until=None):
        return {"deployment_id": deployment_id, "advisory_id": "A1", "ecosystem": "wren", "package": "libz",
                "version": version, "via": ["libz"], "opened_day": opened_day, "fix_by": fix_by,
                "exploited": exploited, "overdue": overdue, "accepted_until": accepted_until}

    def listed(query="", token="ops-tok"):
        status, body = send("GET", "/exposures" + query, token)
        assert status == 200 and body["has_more"] is False, (query, status, body)
        return body["exposures"]

    def totals(query, *numbers):
        names = ("day", "open_exposures", "overdue", "exploited_open", "risk")
        found = send("GET", "/summary" + query, "ops-tok")
        assert found == (200, dict(zip(names, numbers))), (query, found)

    def runs(query, version, last_scan_day):
        found = send("GET", "/deployments/d1" + query, "ops-tok")[1]["deployment"]
        assert (found["packages"], found["last_scan_day"]) == (libz(version) if version else [], last_scan_day), found

    def code(answer, status, name):
        assert answer[0] == status and answer[1]["error"]["code"] == name, answer

    fleet = {"teams": [{"team_id": "t1", "token": "tok-t1"}, {"team_id": "t2", "token": "tok-t2"}],
             "deployments": [{"deployment_id": name, "team_id": team, "criticality": criticality,
                              "windows": [0, 1, 2, 3, 4, 5, 6]}
                             for name, team, criticality in (("d1", "t1", 3), ("d2", "t2", 5),
                                                             ("d3", "t1", 1), ("d4", "t2", 2))],
             "feed_token": "feed-tok", "scanner_token": "scan-tok", "ops_token": "ops-tok"}
    a1 = {"advisory_id": "A1", "ecosystem": "wren", "package": "libz", "severity": 75, "likelihood": 120,
          "day": 3, "ranges": [{"introduced": None, "fixed": "1.1.0"}]}
    record = {"advisory_id": "A1", "ecosystem": "wren", "package": "libz", "severity": 75, "likelihood": 120,
              "ranges": [{"introduced": None, "fixed": "1.1.0"}], "published_day": 3, "exploited_day": None,
              "amended_day": None, "withdrawn_day": None}
    assert send("POST", "/_test/reset", None, fleet) == (204, None)
    # timeline V, requests (1) to (9)
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        assert send("POST", "/releases", "feed-tok", {"ecosystem": "wren", "package": "libz",
                                                      "version": version, "day": 0})[0] == 201
    assert send("POST", "/deployments/d1/scans", "scan-tok", {"day": 1, "packages": libz("1.0.0")})[0] == 200
    assert send("POST", "/advisories", "feed-tok", a1) == (201, {"advisory": record})
    assert listed() == [row("d1", "1.0.0", 3, 33)]
    assert send("POST", "/deployments/d1/scans", "scan-tok", {"day": 10, "packages": libz("1.1.0")})[0] == 200
    assert send("POST", "/advisories/A1/amendments", "feed-tok", {"day": 12, "severity": 95}, "ka") == (
        200, {"advisory": dict(record, severity=95, amended_day=12)})
    late = send("POST", "/deployments/d1/scans", "scan-tok", {"day": 6, "packages": libz("1.2.0")})
    assert late[0] == 200 and late[1]["deployment"]["packages"] == libz("1.1.0")       # R4-a
    assert late[1]["deployment"]["last_scan_day"] == 10 and model.day == 12
    assert send("POST", "/deployments/d2/scans", "scan-tok", {"day": 13, "packages": libz("1.0.0")})[0] == 200
    assert send("POST", "/advisories/A1/exploited", "feed-tok", {"day": 15, "since": 9}) == (
        200, {"advisory": dict(record, severity=95, amended_day=12, exploited_day=9)})
    assert send("POST", "/acceptances", "tok-t2", {"deployment_id": "d2", "advisory_id": "A1", "until": 18,
                                                   "day": 16}, "kc") == (
        201, {"acceptance": {"deployment_id": "d2", "advisory_id": "A1", "from": 16, "until": 18}})
    # S4-20: each day as it is known now
    assert listed() == [row("d2", "1.0.0", 13, 20, True, False, 18)]
    assert listed("?as_of=5") == [row("d1", "1.0.0", 3, 33)]
    for day in (6, 7, 9, 10, 12):
        assert listed(f"?as_of={day}") == [], day
    assert listed("?as_of=13") == [row("d2", "1.0.0", 13, 20, True)]
    totals("?as_of=5", 5, 1, 0, 0, 225)
    totals("?as_of=9", 9, 0, 0, 0, 0)
    totals("?as_of=13", 13, 1, 0, 1, 4750)
    totals("?as_of=15", 15, 1, 0, 1, 4750)
    totals("", 16, 1, 0, 1, 0)
    # S4-22: what d1 runs
    runs("", "1.1.0", 10)
    runs("?as_of=0", None, None)
    runs("?as_of=5", "1.0.0", 1)
    runs("?as_of=6", "1.2.0", 6)
    runs("?as_of=9", "1.2.0", 6)
    runs("?as_of=10", "1.1.0", 10)
    # S4-26: what was known
    assert listed("?as_of=6&known=11") == [row("d1", "1.0.0", 3, 33)]
    assert listed("?as_of=6&known=12") == []
    assert listed("?as_of=6&known=6") == [row("d1", "1.0.0", 3, 33)]
    assert listed("?as_of=9&known=11") == [row("d1", "1.0.0", 3, 33)]
    assert listed("?as_of=10&known=10") == []
    assert listed("?as_of=13&known=13") == listed("?as_of=13&known=14") == [row("d2", "1.0.0", 13, 20)]
    assert listed("?as_of=13&known=15") == [row("d2", "1.0.0", 13, 20, True)]
    assert listed("?as_of=5&known=16") == listed("?as_of=5")
    assert listed("?as_of=16&known=16") == listed()
    totals("?as_of=13&known=14", 13, 1, 0, 0, 475)
    totals("?as_of=13&known=15", 13, 1, 0, 1, 4750)
    totals("?as_of=6&known=11", 6, 1, 0, 0, 225)
    totals("?as_of=6&known=12", 6, 0, 0, 0, 0)
    # S4-25, S4-27: the 422s, the callers, the other parameters
    for query in ("?as_of=5&known=4", "?as_of=5&known=17", "?known=5", "?as_of=5&known=x", "?as_of=5&known=-1",
                  "?as_of=5&known=5.0", "?as_of=5&known=", "?as_of=17&known=17", "?as_of=5&known=6&known=7"):
        assert send("GET", "/exposures" + query, "ops-tok")[0] == 422, query
        assert send("GET", "/summary" + query, "ops-tok")[0] == 422, query
    assert send("GET", "/summary?as_of=5&known=4", "tok-t1")[0] == 403
    assert send("GET", "/exposures?limit=0&as_of=5&known=5", "ops-tok")[0] == 422
    assert listed("?as_of=6&known=11", "tok-t1") == [row("d1", "1.0.0", 3, 33)]
    assert listed("?as_of=6&known=11", "tok-t2") == listed("?as_of=6&known=11&deployment_id=d2") == []
    assert send("GET", "/exposures?as_of=6&known=11&deployment_id=d1", "tok-t2")[0] == 404
    # S4-21: 14 days back and no further; every other request keeps §3
    assert send("POST", "/releases", "feed-tok", {"ecosystem": "wren", "package": "libz", "version": "1.3.0",
                                                  "day": 20})[0] == 201
    assert send("POST", "/deployments/d4/scans", "scan-tok", {"day": 6, "packages": []})[0] == 200
    code(send("POST", "/deployments/d4/scans", "scan-tok", {"day": 5, "packages": libz("1.0.0")}), 409, "stale_time")
    code(send("POST", "/advisories/A1/amendments", "feed-tok", {"day": 19, "severity": 1}), 409, "stale_time")
    code(send("POST", "/acceptances", "ops-tok", {"deployment_id": "nope", "advisory_id": "A1", "until": 19,
                                                  "day": 19}), 409, "stale_time")
    assert send("GET", "/summary", "ops-tok")[1]["day"] == 20
    assert listed() == [row("d2", "1.0.0", 13, 20, True)]             # day 20: the acceptance is over
    totals("", 20, 1, 0, 1, 4750)
    totals("?as_of=18", 18, 1, 0, 1, 0)
    totals("?as_of=19", 19, 1, 0, 1, 4750)
    # S4-28 to S4-31: acceptances
    accept = {"deployment_id": "d2", "advisory_id": "A1", "until": 40, "day": 20}
    code(send("POST", "/acceptances", "feed-tok", accept), 403, "forbidden")
    code(send("POST", "/acceptances", "tok-t1", accept), 404, "not_found")
    code(send("POST", "/acceptances", "ops-tok", dict(accept, deployment_id="nope", advisory_id="nope")),
         404, "not_found")
    code(send("POST", "/acceptances", "tok-t2", dict(accept, advisory_id="nope")), 409, "not_exposed")
    code(send("POST", "/acceptances", "ops-tok", dict(accept, deployment_id="d1")), 409, "not_exposed")
    code(send("POST", "/acceptances", "tok-t2", dict(accept, until=19)), 422, "validation_failed")
    assert send("POST", "/acceptances", "tok-t2", accept, "kc")[0] == 409            # kc was used for another body
    assert send("POST", "/acceptances", "tok-t2", dict(accept, until=18, day=16), "kc")[0] == 201
    assert send("POST", "/acceptances", "tok-t2", dict(accept, until=20))[0] == 201
    assert send("POST", "/acceptances", "ops-tok", accept)[0] == 201
    assert listed() == [row("d2", "1.0.0", 13, 20, True, False, 40)]
    assert listed("?as_of=19") == [row("d2", "1.0.0", 13, 20, True, False, None)]
    assert listed("?as_of=18") == [row("d2", "1.0.0", 13, 20, True, False, 18)]
    # S4-34, S4-35: a plan leaves the accepted exposure out; without the acceptance it is asked for
    upgrade = {"deployment_id": "d2", "ecosystem": "wren", "package": "libz", "version": "1.1.0"}
    assert model.judge({"plan": {"day": 20, "slots": 5, "upgrades": []}}, 20, 5) == []
    assert model.judge({"plan": {"day": 20, "slots": 5, "upgrades": [upgrade]}}, 20, 5) == []
    assert "rule 4" in model.judge({"plan": {"day": 41, "slots": 5, "upgrades": []}}, 41, 5)[0]
    assert send("POST", "/plans", "ops-tok", {"day": 20, "slots": 5}) == (
        201, {"plan": {"day": 20, "slots": 5, "upgrades": []}})
    assert send("POST", "/plans", "ops-tok", {"day": 41, "slots": 5})[1]["plan"]["upgrades"] == [upgrade]
    assert send("POST", "/plans", "ops-tok", {"day": 42, "slots": 5})[1]["plan"]["upgrades"] == [upgrade]  # S4-36
    totals("", 42, 1, 1, 1, 5 * 95 * 10 * 5)
    # S4-12 to S4-14, S4-10: flags and a withdrawn advisory, the Lead's order
    a2 = dict(a1, advisory_id="A2", day=42)
    assert send("POST", "/advisories", "feed-tok", a2)[0] == 201
    for since in (43, -1, "24", 24.5, True, None, [24]):
        code(send("POST", "/advisories/A2/exploited", "feed-tok", {"day": 42, "since": since}),
             422, "validation_failed")
    code(send("POST", "/advisories/A2/exploited", "feed-tok", {"day": 50, "since": 41}), 409, "before_publication")
    code(send("POST", "/advisories/A1/exploited", "feed-tok", {"day": 50, "since": 1}), 409, "already_exploited")
    assert model.day == 42 and [one["advisory_id"] for one in listed()] == ["A1", "A2"]
    withdrawn = send("POST", "/advisories/A1/withdrawal", "feed-tok", {"day": 43}, "kw")
    assert withdrawn == (200, {"advisory": dict(record, severity=95, amended_day=12, exploited_day=9,
                                                withdrawn_day=43)})
    assert send("POST", "/advisories/A1/withdrawal", "feed-tok", {"day": 43}, "kw") == withdrawn and model.repeated
    for path, body in (("amendments", {"day": 44, "severity": 5}), ("withdrawal", {"day": 44}),
                       ("exploited", {"day": 44}), ("exploited", {"day": 44, "since": 1})):
        code(send("POST", "/advisories/A1/" + path, "feed-tok", body), 409, "withdrawn")
    for body in ({"day": 44}, {"severity": 5}, {"day": 44, "severity": 5, "likelihood": 1}, {"day": 44, "ranges": []},
                 {"day": 44, "ranges": [{"introduced": "1.1.0", "fixed": "1.1.0"}]}, {"day": 44, "severity": 101}):
        code(send("POST", "/advisories/A2/amendments", "feed-tok", body), 422, "validation_failed")
    code(send("POST", "/advisories/nope/amendments", "feed-tok", {}), 404, "not_found")
    code(send("POST", "/advisories/A1/withdrawal", "ops-tok", {}), 403, "forbidden")
    code(send("POST", "/advisories", "feed-tok", dict(a1, day=44)), 409, "already_exists")
    assert [one["advisory_id"] for one in listed()] == ["A2"] and listed("?as_of=43") == listed()
    assert [one["advisory_id"] for one in listed("?as_of=42")] == ["A1", "A2"]      # R4-b: not on the withdrawal's day
    assert model.day == 43
    # S4-06, S4-19: an amendment of the ranges closes and opens; of the severity moves fix_by
    amended = send("POST", "/advisories/A2/amendments", "feed-tok", {
        "day": 44, "ranges": [{"introduced": "1.1.0", "fixed": None}], "severity": 30})
    assert amended[1]["advisory"]["amended_day"] == 44 and amended[1]["advisory"]["severity"] == 30
    assert [(one["deployment_id"], one["opened_day"], one["fix_by"]) for one in listed()] == [("d1", 44, 224)]
    assert [(one["deployment_id"], one["opened_day"], one["fix_by"]) for one in listed("?as_of=43")] == [
        ("d2", 42, 72)]
    # S4-37, S4-38: the state of a stage-3 model taken over ("Upgrades"), worked by hand
    old = model_s3.Model()

    def earlier(method, path, token, body, key):
        return old.handle(method, path, token, key, json.dumps(body).encode())

    assert earlier("POST", "/_test/reset", None, fleet, None) == (204, None)
    for number, version in enumerate(("1.0.0", "1.1.0")):
        assert earlier("POST", "/releases", "feed-tok", {"ecosystem": "wren", "package": "libz",
                                                         "version": version, "day": 0}, f"r{number}")[0] == 201
    first = earlier("POST", "/advisories", "feed-tok", a1, "ka")
    assert first[0] == 201 and "amended_day" not in first[1]["advisory"]
    assert earlier("POST", "/deployments/d1/scans", "scan-tok", {"day": 4, "packages": libz("1.0.0")}, "s1")[0] == 200
    upgrade = {"deployment_id": "d1", "ecosystem": "wren", "package": "libz", "version": "1.1.0"}
    assert earlier("POST", "/plans", "ops-tok", {"day": 9, "slots": 1}, "p1")[1]["plan"]["upgrades"] == [upgrade]
    model = Model.from_stage_3(old)
    assert send("GET", "/advisories/A1", "ops-tok") == (200, {"advisory": record})
    assert send("POST", "/advisories", "feed-tok", a1, "ka") == first and model.repeated
    assert listed() == listed("?as_of=9&known=9") == listed("?as_of=5&known=9") == listed("?as_of=5") \
        == [row("d1", "1.0.0", 4, 34)]
    assert listed("?as_of=3") == []
    totals("", 9, 1, 0, 0, 225)
    totals("?as_of=5&known=9", 5, 1, 0, 0, 225)
    for query in ("?as_of=5&known=8", "?as_of=5&known=5"):
        assert send("GET", "/exposures" + query, "ops-tok")[0] == 422, query
        assert send("GET", "/summary" + query, "ops-tok")[0] == 422, query
    code(send("POST", "/deployments/d1/scans", "scan-tok", {"day": 8, "packages": libz("1.0.0")}), 409, "stale_time")
    assert send("POST", "/deployments/d1/scans", "scan-tok", {"day": 9, "packages": libz("1.0.0")})[0] == 200
    assert send("POST", "/releases", "feed-tok", {"ecosystem": "wren", "package": "libz", "version": "1.2.0",
                                                  "day": 30})[0] == 201
    assert send("POST", "/deployments/d1/scans", "scan-tok", {"day": 16, "packages": libz("1.0.0")})[0] == 200
    code(send("POST", "/deployments/d1/scans", "scan-tok", {"day": 15, "packages": libz("1.0.0")}), 409, "stale_time")
    assert send("POST", "/advisories/A1/exploited", "feed-tok", {"day": 30, "since": 4})[0] == 200
    assert listed("?as_of=5") == [row("d1", "1.0.0", 4, 34, True)]                # R4-e: as it is known now
    assert listed("?as_of=5&known=29") == [row("d1", "1.0.0", 4, 34)]
    assert send("POST", "/advisories/A1/amendments", "feed-tok", {"day": 31, "severity": 95})[0] == 200
    assert listed() == [row("d1", "1.0.0", 4, 11, True, True)]
    assert listed("?as_of=30") == listed("?as_of=5") == [row("d1", "1.0.0", 4, 34, True)]
    totals("", 31, 1, 1, 1, 3 * 95 * 10 * 5)
    totals("?as_of=5", 5, 1, 0, 1, 3 * 75 * 10)
    print("model self-check ok (stage 4)")


if __name__ == "__main__":
    self_check()
