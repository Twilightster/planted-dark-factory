"""Reference model of Exposure, stage 1: a small, slow, plainly correct program that keeps the
same records in memory and answers the same calls.

Written by the Spec Tester from spec/stage-1.md alone. It never reads, imports or runs
product code. Standard library only. Readings the text leaves open follow DECISIONS.md.

    model = Model()
    status, body = model.handle("POST", "/releases", token, key, raw_bytes)

`body` is the parsed JSON answer (None for 204). Refusals are {"error": {"code", "message"}};
only the code is meant to be compared. Plans follow the starting policy of §14, word by word.
"""
from __future__ import annotations

import copy
import json
import re
import urllib.parse

VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\Z")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")
ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}\Z")


class Refuse(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def bad():
    return Refuse(422, "validation_failed")


def missing():
    return Refuse(404, "not_found")


def number(text):
    """§3: versions compare component by component, as numbers."""
    return tuple(int(part) for part in text.split("."))


def is_int(value, low, high=None):
    return (type(value) is int and value >= low and (high is None or value <= high))


def is_version(value):
    return isinstance(value, str) and VERSION.match(value) is not None


def is_name(value):
    return isinstance(value, str) and NAME.match(value) is not None


def is_id(value):
    return isinstance(value, str) and ID.match(value) is not None


def fields(value, *names):
    """§4: an object with exactly the named fields; a missing or unnamed field is 422."""
    if not isinstance(value, dict) or set(value) != set(names):
        raise bad()
    return [value[name] for name in names]


def inside(version, ranges):
    """§3: v is inside a range when introduced is null or v >= introduced, and fixed is null
    or v is older than fixed."""
    v = number(version)
    return any((r["introduced"] is None or v >= number(r["introduced"])) and
               (r["fixed"] is None or v < number(r["fixed"])) for r in ranges)


def fix_days(severity):
    """§9: +7 for 90 or more, +30 for 70 to 89, +90 for 40 to 69, +180 below 40."""
    return 7 if severity >= 90 else 30 if severity >= 70 else 90 if severity >= 40 else 180


def checked_windows(value):
    if (not isinstance(value, list) or not value or any(not is_int(w, 0, 6) for w in value)
            or len(set(value)) != len(value)):
        raise bad()
    return list(value)


class Model:
    KEYED = ("releases", "advisories", "exploited", "scans", "changes", "tokens", "plans")

    def __init__(self):
        self.wipe()

    def wipe(self):
        self.teams = set()
        self.deployments = {}      # id -> {team_id, criticality, windows, packages{}, last_scan_day}
        self.tokens = {}           # token in use -> caller: "feed", "scanner", "ops", ("team", id)
        self.used_tokens = set()   # every token any caller holds or has held
        self.releases = {}         # package -> set of versions
        self.advisories = {}       # id -> advisory as answered
        self.exposures = {}        # (deployment_id, advisory_id) -> {opened_day, fix_by}
        self.plans = {}            # day -> plan as answered
        self.keys = {}             # (caller, key) -> (path, body, status, answer)
        self.day = 0
        self.repeated = False      # the last call was a recognised repeat (§12)

    # ---- state transfer (§13): the model's own document is a copy of its records ----------
    def export(self):
        return copy.deepcopy(self.__dict__)

    def restore(self, document):
        self.__dict__ = copy.deepcopy(document)

    # ---- one call -------------------------------------------------------------------------
    def handle(self, method, target, token=None, key=None, raw=None):
        """Returns (status, body). `raw` is the request body as bytes or None."""
        self.repeated = False
        try:
            status, body = self.route(method, target, token, key, raw)
        except Refuse as no:
            return no.status, {"error": {"code": no.code, "message": no.code}}
        return status, body

    def route(self, method, target, token, key, raw):
        split = urllib.parse.urlsplit(target)
        parts = [part for part in split.path.split("/") if part != ""]
        query = urllib.parse.parse_qs(split.query, keep_blank_values=True)
        if split.path == "/health" and method == "GET":
            return 200, {"status": "ok"}
        if split.path == "/_test/reset" and method == "POST":
            return self.reset(raw)
        if split.path.startswith("/_test/"):
            raise missing()                      # export and import go through export()/restore()

        shape = (method, parts[0] if parts else "", len(parts), parts[2] if len(parts) == 3 else "")
        routes = {
            ("POST", "releases", 1, ""): ("releases", ("feed",)),
            ("POST", "advisories", 1, ""): ("advisories", ("feed",)),
            ("POST", "advisories", 3, "exploited"): ("exploited", ("feed",)),
            ("GET", "advisories", 2, ""): ("advisory", ("ops",)),
            ("POST", "deployments", 3, "scans"): ("scans", ("scanner",)),
            ("GET", "deployments", 2, ""): ("deployment", ("ops", "team")),
            ("POST", "deployments", 3, "changes"): ("changes", ("ops",)),
            ("POST", "tokens", 1, ""): ("tokens", ("ops",)),
            ("GET", "exposures", 1, ""): ("listing", ("ops", "team")),
            ("POST", "plans", 1, ""): ("plans", ("ops",)),
            ("GET", "summary", 1, ""): ("summary", ("ops",)),
        }
        # 1. the token (§5)
        caller = self.tokens.get(token) if isinstance(token, str) else None
        if caller is None:
            raise Refuse(401, "unauthenticated")
        if shape not in routes:
            raise missing()
        name, allowed = routes[shape]
        # 2. what the caller may do
        kind = "team" if isinstance(caller, tuple) else caller
        if kind not in allowed:
            raise Refuse(403, "forbidden")
        # 3. the ids in the path
        if name in ("exploited", "advisory") and parts[1] not in self.advisories:
            raise missing()
        if name in ("scans", "deployment", "changes"):
            found = self.deployments.get(parts[1])
            if found is None or (kind == "team" and found["team_id"] != caller[1]):
                raise missing()          # §5: another team's deployment is 404 to a team
        if name == "advisory":
            return 200, {"advisory": copy.deepcopy(self.advisories[parts[1]])}
        if name == "deployment":
            return 200, {"deployment": self.record(parts[1])}
        if name == "listing":
            return self.listing(caller, kind, query)
        if name == "summary":
            return 200, self.summary()

        # 4. the body, and the key the request must carry (§12)
        body = self.parse(raw)
        check = getattr(self, "check_" + name)
        check(body)
        if not isinstance(key, str) or not 1 <= len(key) <= 200:
            raise bad()
        # 5. a repeated key
        where = (repr(caller), key)
        if where in self.keys:
            path, first, status, answer = self.keys[where]
            if path == split.path and first == body:
                self.repeated = True
                return status, copy.deepcopy(answer)
            raise Refuse(409, "idempotency_key_reuse")
        # 6. stale_time, 7. the state the request needs
        try:
            if body["day"] < self.day:
                raise Refuse(409, "stale_time")
            status, answer = getattr(self, "do_" + name)(body, parts)
        except Refuse as no:
            status, answer = no.status, {"error": {"code": no.code, "message": no.code}}
        else:
            self.day = body["day"]       # §3: rises only with a 200 or 201
        self.keys[where] = (split.path, copy.deepcopy(body), status, copy.deepcopy(answer))
        return status, answer

    @staticmethod
    def parse(raw):
        try:
            body = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            raise bad()
        if not isinstance(body, dict):
            raise bad()
        return body

    # ---- reset (§4) -----------------------------------------------------------------------
    def reset(self, raw):
        try:
            body = self.parse(raw)
            teams, deployments, feed, scanner, ops = fields(
                body, "teams", "deployments", "feed_token", "scanner_token", "ops_token")
            if not isinstance(teams, list) or not isinstance(deployments, list):
                raise bad()
            tokens, team_ids, records = [feed, scanner, ops], [], {}
            for team in teams:
                team_id, token = fields(team, "team_id", "token")
                if not is_id(team_id):
                    raise bad()
                team_ids.append(team_id)
                tokens.append(token)
            if any(not isinstance(t, str) or t == "" for t in tokens):
                raise bad()
            if len(set(tokens)) != len(tokens) or len(set(team_ids)) != len(team_ids):
                raise bad()
            for one in deployments:
                deployment_id, team_id, criticality, windows = fields(
                    one, "deployment_id", "team_id", "criticality", "windows")
                if (not is_id(deployment_id) or deployment_id in records
                        or not isinstance(team_id, str) or team_id not in team_ids
                        or not is_int(criticality, 1, 5)):
                    raise bad()
                records[deployment_id] = {"team_id": team_id, "criticality": criticality,
                                          "windows": checked_windows(windows), "packages": {},
                                          "last_scan_day": None}
        except Refuse as no:
            return no.status, {"error": {"code": no.code, "message": no.code}}
        self.wipe()
        self.teams, self.deployments = set(team_ids), records
        self.tokens = {feed: "feed", scanner: "scanner", ops: "ops"}
        for team in teams:
            self.tokens[team["token"]] = ("team", team["team_id"])
        self.used_tokens = set(self.tokens)
        return 204, None

    # ---- bodies ---------------------------------------------------------------------------
    @staticmethod
    def check_releases(body):
        package, version, day = fields(body, "package", "version", "day")
        if not (is_name(package) and is_version(version) and is_int(day, 0)):
            raise bad()

    @staticmethod
    def check_advisories(body):
        advisory_id, package, ranges, severity, likelihood, day = fields(
            body, "advisory_id", "package", "ranges", "severity", "likelihood", "day")
        if not (is_id(advisory_id) and is_name(package) and isinstance(ranges, list)
                and 1 <= len(ranges) <= 10 and is_int(severity, 0, 100)
                and is_int(likelihood, 0, 1000) and is_int(day, 0)):
            raise bad()
        for one in ranges:
            introduced, fixed = fields(one, "introduced", "fixed")
            for bound in (introduced, fixed):
                if bound is not None and not is_version(bound):
                    raise bad()
            if introduced is not None and fixed is not None and not number(introduced) < number(fixed):
                raise bad()              # §3: when both are versions, introduced is older

    @staticmethod
    def check_exploited(body):
        (day,) = fields(body, "day")
        if not is_int(day, 0):
            raise bad()

    @staticmethod
    def check_scans(body):
        day, packages = fields(body, "day", "packages")
        if not is_int(day, 0) or not isinstance(packages, list):
            raise bad()
        seen = set()
        for one in packages:
            package, version = fields(one, "package", "version")
            if not (is_name(package) and is_version(version)) or package in seen:
                raise bad()              # §8: a package listed twice is 422
            seen.add(package)

    @staticmethod
    def check_changes(body):
        if not isinstance(body, dict) or not set(body) <= {"day", "criticality", "windows"}:
            raise bad()
        if "day" not in body or not is_int(body["day"], 0) or len(body) < 2:
            raise bad()                  # §8: day and at least one of criticality and windows
        if "criticality" in body and not is_int(body["criticality"], 1, 5):
            raise bad()
        if "windows" in body:
            checked_windows(body["windows"])

    @staticmethod
    def check_tokens(body):
        if not isinstance(body, dict) or ("role" in body) == ("team_id" in body):
            raise bad()                  # §5: exactly one of role and team_id
        who = "role" if "role" in body else "team_id"
        subject, token, day = fields(body, who, "token", "day")
        if not isinstance(token, str) or token == "" or not is_int(day, 0):
            raise bad()
        if who == "role" and subject not in ("feed", "scanner"):
            raise bad()
        if who == "team_id" and not isinstance(subject, str):
            raise bad()

    @staticmethod
    def check_plans(body):
        day, slots = fields(body, "day", "slots")
        if not is_int(day, 0) or not is_int(slots, 0, 1000):
            raise bad()

    # ---- the state the request needs, and what it changes ------------------------------------
    def do_releases(self, body, parts):
        if body["version"] in self.releases.get(body["package"], ()):
            raise Refuse(409, "already_released")
        self.releases.setdefault(body["package"], set()).add(body["version"])
        return 201, {"release": {"package": body["package"], "version": body["version"],
                                 "day": body["day"]}}

    def do_advisories(self, body, parts):
        if body["advisory_id"] in self.advisories:
            raise Refuse(409, "already_exists")
        advisory = {"advisory_id": body["advisory_id"], "package": body["package"],
                    "ranges": copy.deepcopy(body["ranges"]), "severity": body["severity"],
                    "likelihood": body["likelihood"], "published_day": body["day"],
                    "exploited_day": None}
        self.advisories[body["advisory_id"]] = advisory
        for deployment_id in self.deployments:           # §9: opens through the publication
            self.settle(deployment_id, body["advisory_id"], body["day"])
        return 201, {"advisory": copy.deepcopy(advisory)}

    def do_exploited(self, body, parts):
        advisory = self.advisories[parts[1]]
        if advisory["exploited_day"] is not None:
            raise Refuse(409, "already_exploited")
        advisory["exploited_day"] = body["day"]
        return 200, {"advisory": copy.deepcopy(advisory)}

    def do_scans(self, body, parts):
        for one in body["packages"]:
            if one["version"] not in self.releases.get(one["package"], ()):
                raise Refuse(409, "unknown_release")
        record = self.deployments[parts[1]]
        record["packages"] = {one["package"]: one["version"] for one in body["packages"]}
        record["last_scan_day"] = body["day"]
        for advisory_id in self.advisories:               # §9: opens or closes through a scan
            self.settle(parts[1], advisory_id, body["day"])
        return 200, {"deployment": self.record(parts[1])}

    def do_changes(self, body, parts):
        record = self.deployments[parts[1]]
        if "criticality" in body:
            record["criticality"] = body["criticality"]
        if "windows" in body:
            record["windows"] = list(body["windows"])
        return 200, {"deployment": self.record(parts[1])}

    def do_tokens(self, body, parts):
        if "team_id" in body:
            if body["team_id"] not in self.teams:
                raise missing()
            caller, answer = ("team", body["team_id"]), {"team_id": body["team_id"]}
        else:
            caller, answer = body["role"], {"role": body["role"]}
        if body["token"] in self.used_tokens:
            raise Refuse(409, "token_taken")
        for old in [t for t, who in self.tokens.items() if who == caller]:
            del self.tokens[old]                          # the old token is unknown from now on
        self.tokens[body["token"]] = caller
        self.used_tokens.add(body["token"])
        answer["day"] = body["day"]
        return 200, {"token": answer}

    def do_plans(self, body, parts):
        if body["day"] in self.plans:
            raise Refuse(409, "already_planned")
        plan = {"day": body["day"], "slots": body["slots"],
                "upgrades": self.baseline(body["day"], body["slots"])}
        self.plans[body["day"]] = plan
        return 201, {"plan": copy.deepcopy(plan)}

    # ---- exposures (§1 rule 2, §9) ----------------------------------------------------------
    def holds(self, deployment_id, advisory_id):
        advisory = self.advisories[advisory_id]
        version = self.deployments[deployment_id]["packages"].get(advisory["package"])
        return version is not None and inside(version, advisory["ranges"])

    def settle(self, deployment_id, advisory_id, day):
        pair = (deployment_id, advisory_id)
        if self.holds(deployment_id, advisory_id):
            if pair not in self.exposures:                # opens; fix_by is set once (rule 5)
                severity = self.advisories[advisory_id]["severity"]
                self.exposures[pair] = {"opened_day": day, "fix_by": day + fix_days(severity)}
        else:
            self.exposures.pop(pair, None)                # closes

    def exposure(self, pair):
        advisory = self.advisories[pair[1]]
        kept = self.exposures[pair]
        return {"deployment_id": pair[0], "advisory_id": pair[1], "package": advisory["package"],
                "version": self.deployments[pair[0]]["packages"][advisory["package"]],
                "opened_day": kept["opened_day"], "fix_by": kept["fix_by"],
                "exploited": advisory["exploited_day"] is not None,
                "overdue": self.day > kept["fix_by"]}

    def weight(self, pair, day):
        """§11, with the criticality the deployment has on that day."""
        advisory = self.advisories[pair[1]]
        flagged = advisory["exploited_day"] is not None and advisory["exploited_day"] <= day
        return (self.deployments[pair[0]]["criticality"] * advisory["severity"]
                * (10 if flagged else 1) * (5 if day > self.exposures[pair]["fix_by"] else 1))

    def record(self, deployment_id):
        kept = self.deployments[deployment_id]
        return {"deployment_id": deployment_id, "team_id": kept["team_id"],
                "criticality": kept["criticality"], "windows": list(kept["windows"]),
                "packages": [{"package": p, "version": kept["packages"][p]}
                             for p in sorted(kept["packages"])],
                "last_scan_day": kept["last_scan_day"]}

    def listing(self, caller, kind, query):
        if any(len(values) != 1 for values in query.values()):
            raise bad()
        limit, after, only = 100, None, None
        if "limit" in query:
            text = query["limit"][0]
            if not re.match(r"[0-9]{1,9}\Z", text) or not 1 <= int(text) <= 500:
                raise bad()
            limit = int(text)
        if "after" in query:
            halves = query["after"][0].split("/")
            if len(halves) != 2 or not is_id(halves[0]) or not is_id(halves[1]):
                raise bad()
            after = (halves[0], halves[1])
        if "deployment_id" in query:
            only = query["deployment_id"][0]
            found = self.deployments.get(only)
            if found is None or (kind == "team" and found["team_id"] != caller[1]):
                raise missing()
        pairs = sorted(pair for pair in self.exposures
                       if (only is None or pair[0] == only)
                       and (kind != "team" or self.deployments[pair[0]]["team_id"] == caller[1])
                       and (after is None or pair > after))
        return 200, {"exposures": [self.exposure(pair) for pair in pairs[:limit]],
                     "has_more": len(pairs) > limit}

    def summary(self):
        pairs = list(self.exposures)
        return {"day": self.day, "open_exposures": len(pairs),
                "overdue": sum(1 for pair in pairs if self.day > self.exposures[pair]["fix_by"]),
                "exploited_open": sum(1 for pair in pairs
                                      if self.advisories[pair[1]]["exploited_day"] is not None),
                "risk": sum(self.weight(pair, self.day) for pair in pairs)}

    # ---- plans (§1 rules 3 and 4, §10, §14) ---------------------------------------------------
    def closing(self, pair):
        """Released versions newer than the one the deployment runs that lie outside every
        range of the advisory, oldest first."""
        advisory = self.advisories[pair[1]]
        runs = self.deployments[pair[0]]["packages"][advisory["package"]]
        return sorted((v for v in self.releases.get(advisory["package"], ())
                       if number(v) > number(runs) and not inside(v, advisory["ranges"])),
                      key=number)

    def baseline(self, day, slots):
        """§14, in its own words."""
        listed = [pair for pair in self.exposures
                  if day % 7 in self.deployments[pair[0]]["windows"] and self.closing(pair)]
        listed.sort(key=lambda pair: (-self.weight(pair, day), pair[0], pair[1]))
        upgrades, done = [], set()
        for pair in listed:
            if len(upgrades) >= slots:
                break
            package = self.advisories[pair[1]]["package"]
            if (pair[0], package) not in done:
                done.add((pair[0], package))
                upgrades.append({"deployment_id": pair[0], "package": package,
                                 "version": self.closing(pair)[0]})
        return upgrades

    def judge(self, plan_body, day, slots):
        """Rules 3 and 4 of §1 for a plan the service made on this state (checked before the
        model makes its own plan for the day). Returns a list of what is wrong; empty is lawful."""
        wrong = []
        if (not isinstance(plan_body, dict) or set(plan_body) != {"plan"}
                or not isinstance(plan_body["plan"], dict)
                or set(plan_body["plan"]) != {"day", "slots", "upgrades"}
                or not isinstance(plan_body["plan"]["upgrades"], list)):
            return ["the answer is not {plan: {day, slots, upgrades}}"]
        plan = plan_body["plan"]
        if (plan["day"], plan["slots"]) != (day, slots):
            wrong.append("day or slots are not the ones asked for")
        if len(plan["upgrades"]) > slots:
            wrong.append("rule 3: more than `slots` upgrades")
        done = set()
        for upgrade in plan["upgrades"]:
            if not isinstance(upgrade, dict) or set(upgrade) != {"deployment_id", "package", "version"}:
                wrong.append(f"an upgrade is not {{deployment_id, package, version}}: {upgrade!r}")
                continue
            record = self.deployments.get(upgrade["deployment_id"])
            if record is None:
                wrong.append(f"rule 3: unknown deployment {upgrade!r}")
                continue
            if day % 7 not in record["windows"]:
                wrong.append(f"rule 3: the day is not in the windows of {upgrade!r}")
            runs = record["packages"].get(upgrade["package"])
            if runs is None:
                wrong.append(f"rule 3: the deployment does not run the package of {upgrade!r}")
            elif (upgrade["version"] not in self.releases.get(upgrade["package"], ())
                  or not number(upgrade["version"]) > number(runs)):
                wrong.append(f"rule 3: not a released version newer than {runs}: {upgrade!r}")
            if (upgrade["deployment_id"], upgrade["package"]) in done:
                wrong.append(f"rule 3: a second upgrade for {upgrade!r}")
            done.add((upgrade["deployment_id"], upgrade["package"]))
        if len(plan["upgrades"]) < slots:
            for pair in sorted(self.exposures):
                package = self.advisories[pair[1]]["package"]
                if (day % 7 in self.deployments[pair[0]]["windows"]
                        and (pair[0], package) not in done and self.closing(pair)):
                    wrong.append(f"rule 4: fewer than `slots` upgrades, yet {pair[0]} {package} "
                                 f"-> {self.closing(pair)[0]} would close {pair[1]}")
                    break
        return wrong


def self_check():
    """A worked example from the text, by hand: fleet with d1 (criticality 3, windows [0, 3])."""
    model, count = Model(), [0]

    def send(method, path, token, body=None):
        count[0] += 1
        raw = None if body is None else json.dumps(body).encode()
        return model.handle(method, path, token, f"k{count[0]}", raw)

    fleet = {"teams": [{"team_id": "t1", "token": "T"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                              "windows": [0, 3]}],
             "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
    assert send("POST", "/_test/reset", None, fleet) == (204, None)
    assert send("POST", "/releases", "F", {"package": "libz", "version": "1.0.0", "day": 0})[0] == 201
    assert send("POST", "/releases", "F", {"package": "libz", "version": "1.10.0", "day": 0})[0] == 201
    assert send("POST", "/releases", "F", {"package": "libz", "version": "1.9.0", "day": 0})[0] == 201
    advisory = {"advisory_id": "A1", "package": "libz", "severity": 75, "likelihood": 120, "day": 0,
                "ranges": [{"introduced": "1.0.0", "fixed": "1.9.0"}]}
    assert send("POST", "/advisories", "F", advisory)[0] == 201
    scan = {"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]}
    assert send("POST", "/deployments/d1/scans", "S", scan)[0] == 200
    want = {"deployment_id": "d1", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
            "opened_day": 4, "fix_by": 34, "exploited": False, "overdue": False}
    assert send("GET", "/exposures", "T") == (200, {"exposures": [want], "has_more": False})
    assert send("GET", "/summary", "O")[1] == {"day": 4, "open_exposures": 1, "overdue": 0,
                                               "exploited_open": 0, "risk": 225}
    assert send("POST", "/advisories/A1/exploited", "F", {"day": 9})[0] == 200
    assert send("GET", "/summary", "O")[1]["risk"] == 2250
    assert send("POST", "/plans", "O", {"day": 9, "slots": 5})[1]["plan"]["upgrades"] == []   # 9 mod 7 = 2
    assert send("POST", "/plans", "O", {"day": 9, "slots": 1})[1]["error"]["code"] == "already_planned"
    assert send("POST", "/plans", "O", {"day": 8, "slots": 1})[1]["error"]["code"] == "stale_time"
    plan = send("POST", "/plans", "O", {"day": 35, "slots": 5})                    # 35 mod 7 = 0
    assert plan == (201, {"plan": {"day": 35, "slots": 5, "upgrades": [
        {"deployment_id": "d1", "package": "libz", "version": "1.9.0"}]}}), plan
    assert send("GET", "/summary", "O")[1] == {"day": 35, "open_exposures": 1, "overdue": 1,
                                               "exploited_open": 1, "risk": 11250}
    assert send("POST", "/releases", "F", {"package": "libz", "version": "2.0.0", "day": 3}) == (
        409, {"error": {"code": "stale_time", "message": "stale_time"}})
    print("model self-check ok")


if __name__ == "__main__":
    self_check()
