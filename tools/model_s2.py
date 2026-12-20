"""Reference model of Exposure, stage 2: the stage-1 model (tools/model_s1.py) with ecosystems,
the four version orders and "the same version", slots, yanks, freezes and the takeover of a
stage-1 state.

Written by the Spec Tester from spec/stage-2.md and spec/stage-1.md alone. It never reads,
imports or runs product code. Standard library only. Readings the text leaves open follow
DECISIONS.md (R2-a..R2-e and the order of checks on a yank and a freeze).

    model = Model()
    status, body = model.handle("POST", "/releases", token, key, raw_bytes)

Plans follow "A starting policy" of stage 2, word by word. `judge` checks a plan the service
made against rules 3 and 4 of §1 as stage 2 writes them.
"""
from __future__ import annotations

import copy
import json
import re
import urllib.parse

import model_s1
from model_s1 import Refuse, bad, fields, is_id, is_int, is_name, missing

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
NUM = r"(?:0|[1-9][0-9]{0,8})"       # "a number": decimal, at most 9 digits, no leading zero
IDENT = re.compile(r"[0-9A-Za-z-]+")
PLAIN = re.compile(rf"({NUM})\.({NUM})\.({NUM})")
HERON = re.compile(rf"(?:({NUM})!)?({NUM}(?:\.{NUM}){{0,4}})(?:(a|b|rc)({NUM})|\.(post|dev)({NUM}))?")
CRANE = re.compile(rf"(?:({NUM}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?")
SUFFIX = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}     # heron rule 3


# ---- versions: text -> a key that sorts in the ecosystem's order; None: not a version -------
def key_plain(text):
    found = PLAIN.fullmatch(text)
    return tuple(int(part) for part in found.groups()) if found else None


def key_wren(text):
    rest, plus, build = text.partition("+")
    if plus and not all(IDENT.fullmatch(one) for one in build.split(".")):
        return None
    core, dash, pre = rest.partition("-")
    numbers = key_plain(core)
    if numbers is None:
        return None
    if not dash:
        return numbers, (1,)                    # 2. without a pre-release is newer
    made = []
    for one in pre.split("."):
        if not IDENT.fullmatch(one):
            return None
        if one.isdigit():
            if not re.fullmatch(NUM, one):
                return None                     # "made only of digits is numeric and must be a number"
            made.append((1, int(one)))          # 3. "a numeric identifier is newer than an alphanumeric one"
        else:
            made.append((0, one))
    return numbers, (0, tuple(made))            # a shorter tuple that begins a longer one is older; 4. no build


def key_heron(text):
    found = HERON.fullmatch(text)
    if not found:
        return None
    epoch, release, pre, pre_n, late, late_n = found.groups()
    parts = [int(part) for part in release.split(".")]
    return (int(epoch or 0), tuple(parts + [0] * (5 - len(parts))), SUFFIX[pre or late],
            int(pre_n or late_n or 0))


def crane_part(part):
    """Alternating runs, each pair (non-digits, digits); `~` < end of the run < letters < `.` < `+`."""
    def rank(char):
        return 0 if char == "~" else 300 if char == "." else 301 if char == "+" else 2 + ord(char)

    runs = []
    for other, digits in re.findall(r"([^0-9]*)([0-9]*)", part):
        runs.append((tuple(rank(char) for char in other) + (1,), int(digits) if digits else 0))
    return tuple(runs + [((1,), 0)] * (70 - len(runs)))      # runs that are not there are empty


def key_crane(text):
    found = CRANE.fullmatch(text)
    if not found:
        return None
    epoch, upstream, revision = found.groups()
    if re.search(r"[0-9]{10}", upstream) or re.search(r"[0-9]{10}", revision or ""):
        return None                             # "A run of digits in either is at most 9 digits long"
    return int(epoch or 0), crane_part(upstream), crane_part(revision if revision is not None else "0")


KEYS = {"plain": key_plain, "wren": key_wren, "heron": key_heron, "crane": key_crane}


def vkey(ecosystem, text):
    """The order key of a version text of that ecosystem; None when it is not one (422)."""
    if not isinstance(text, str) or len(text) > 64:
        return None
    return KEYS[ecosystem](text)


def inside(ecosystem, version, ranges):
    v = vkey(ecosystem, version)
    return any((r["introduced"] is None or v >= vkey(ecosystem, r["introduced"])) and
               (r["fixed"] is None or v < vkey(ecosystem, r["fixed"])) for r in ranges)


def with_ecosystem(body, *names):
    """A body that may carry "ecosystem": without it the package is in plain; any other
    value (null too, R2-a) is 422. Returns the ecosystem and the named fields."""
    if not isinstance(body, dict):
        raise bad()
    ecosystem = body.get("ecosystem", "plain")
    if not isinstance(ecosystem, str) or ecosystem not in ECOSYSTEMS:
        raise bad()
    return [ecosystem] + fields({name: value for name, value in body.items() if name != "ecosystem"}, *names)


class Model(model_s1.Model):
    def wipe(self):
        super().wipe()
        self.releases = {}         # (ecosystem, package) -> {order key: text as released}
        self.yanked = set()        # (ecosystem, package, order key)
        self.freezes = {}          # deployment_id -> [(from, until)]

    @classmethod
    def from_stage_1(cls, old):
        """Stage 2 "Upgrades": the state of a stage-1 model, every package in plain. The kept
        answers stay as stage 1 gave them ("repeated exactly as it was")."""
        new = cls()
        state = old.export()
        for name in ("teams", "tokens", "used_tokens", "exposures", "plans", "keys", "day"):
            setattr(new, name, state[name])
        new.releases = {("plain", package): {key_plain(text): text for text in versions}
                        for package, versions in state["releases"].items()}
        new.advisories = {advisory_id: dict(one, ecosystem="plain")
                          for advisory_id, one in state["advisories"].items()}
        new.deployments = {deployment_id: dict(one, packages={("plain", package): text
                                                              for package, text in one["packages"].items()})
                           for deployment_id, one in state["deployments"].items()}
        return new

    # ---- one call: §4's order of checks, with the two new POSTs ------------------------------
    def route(self, method, target, token, key, raw):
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
            ("POST", "yanks", 1, ""): ("yanks", ("feed",)),
            ("POST", "freezes", 1, ""): ("freezes", ("ops", "team")),
        }
        caller = self.tokens.get(token) if isinstance(token, str) else None
        if caller is None:
            raise Refuse(401, "unauthenticated")
        if shape not in routes:
            raise missing()
        name, allowed = routes[shape]
        kind = "team" if isinstance(caller, tuple) else caller
        if kind not in allowed:
            raise Refuse(403, "forbidden")
        if name in ("exploited", "advisory") and parts[1] not in self.advisories:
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
        self.caller, self.kind = caller, kind
        try:
            if body["day"] < self.day:
                raise Refuse(409, "stale_time")
            status, answer = getattr(self, "do_" + name)(body, parts)
        except Refuse as no:
            status, answer = no.status, {"error": {"code": no.code, "message": no.code}}
        else:
            self.day = body["day"]
        self.keys[where] = (split.path, copy.deepcopy(body), status, copy.deepcopy(answer))
        return status, answer

    # ---- bodies -------------------------------------------------------------------------------
    @staticmethod
    def check_releases(body):
        ecosystem, package, version, day = with_ecosystem(body, "package", "version", "day")
        if not (is_name(package) and vkey(ecosystem, version) is not None and is_int(day, 0)):
            raise bad()

    check_yanks = check_releases

    @staticmethod
    def check_advisories(body):
        ecosystem, advisory_id, package, ranges, severity, likelihood, day = with_ecosystem(
            body, "advisory_id", "package", "ranges", "severity", "likelihood", "day")
        if not (is_id(advisory_id) and is_name(package) and isinstance(ranges, list)
                and 1 <= len(ranges) <= 10 and is_int(severity, 0, 100)
                and is_int(likelihood, 0, 1000) and is_int(day, 0)):
            raise bad()
        for one in ranges:
            introduced, fixed = fields(one, "introduced", "fixed")
            for bound in (introduced, fixed):
                if bound is not None and vkey(ecosystem, bound) is None:
                    raise bad()                  # "A range's bounds are in its advisory's ecosystem."
            if introduced is not None and fixed is not None \
                    and not vkey(ecosystem, introduced) < vkey(ecosystem, fixed):
                raise bad()                      # the same version is not older

    @staticmethod
    def check_scans(body):
        day, packages = fields(body, "day", "packages")
        if not is_int(day, 0) or not isinstance(packages, list):
            raise bad()
        seen = set()
        for one in packages:
            ecosystem, package, version = with_ecosystem(one, "package", "version")
            if not (is_name(package) and vkey(ecosystem, version) is not None) or (ecosystem, package) in seen:
                raise bad()                      # a package is its ecosystem and its name together
            seen.add((ecosystem, package))

    @staticmethod
    def check_freezes(body):
        deployment_id, start, until, day = fields(body, "deployment_id", "from", "until", "day")
        if not (is_id(deployment_id) and is_int(day, 0) and is_int(start, day) and is_int(until, start)):
            raise bad()                          # "from is a day, at least day; until is a day, at least from"

    # ---- the state the request needs, and what it changes ------------------------------------
    @staticmethod
    def named(body):
        ecosystem = body.get("ecosystem", "plain")
        return (ecosystem, body["package"]), vkey(ecosystem, body["version"])

    def do_releases(self, body, parts):
        package, key = self.named(body)
        if key in self.releases.get(package, ()):
            raise Refuse(409, "already_released")          # the same version, however written
        self.releases.setdefault(package, {})[key] = body["version"]
        return 201, {"release": {"ecosystem": package[0], "package": package[1],
                                 "version": body["version"], "day": body["day"]}}

    def do_advisories(self, body, parts):
        if body["advisory_id"] in self.advisories:
            raise Refuse(409, "already_exists")
        advisory = {"advisory_id": body["advisory_id"], "ecosystem": body.get("ecosystem", "plain"),
                    "package": body["package"], "ranges": copy.deepcopy(body["ranges"]),
                    "severity": body["severity"], "likelihood": body["likelihood"],
                    "published_day": body["day"], "exploited_day": None}
        self.advisories[body["advisory_id"]] = advisory
        for deployment_id in self.deployments:
            self.settle(deployment_id, body["advisory_id"], body["day"])
        return 201, {"advisory": copy.deepcopy(advisory)}

    def do_scans(self, body, parts):
        for one in body["packages"]:
            package, key = self.named(one)
            if key not in self.releases.get(package, ()):
                raise Refuse(409, "unknown_release")       # a yanked release may still be reported
        record = self.deployments[parts[1]]
        record["packages"] = {self.named(one)[0]: one["version"] for one in body["packages"]}
        record["last_scan_day"] = body["day"]
        for advisory_id in self.advisories:
            self.settle(parts[1], advisory_id, body["day"])
        return 200, {"deployment": self.record(parts[1])}

    def do_yanks(self, body, parts):
        package, key = self.named(body)
        if key not in self.releases.get(package, ()):
            raise Refuse(409, "unknown_release")
        if package + (key,) in self.yanked:
            raise Refuse(409, "already_yanked")
        self.yanked.add(package + (key,))
        return 200, {"yank": {"ecosystem": package[0], "package": package[1],
                              "version": self.releases[package][key], "day": body["day"]}}

    def do_freezes(self, body, parts):
        found = self.deployments.get(body["deployment_id"])
        if found is None or (self.kind == "team" and found["team_id"] != self.caller[1]):
            raise missing()                      # "An unknown deployment, or another team's to a team"
        self.freezes.setdefault(body["deployment_id"], []).append((body["from"], body["until"]))
        return 201, {"freeze": {"deployment_id": body["deployment_id"], "from": body["from"],
                                "until": body["until"], "day": body["day"]}}

    # ---- exposures ------------------------------------------------------------------------------
    def package_of(self, advisory_id):
        advisory = self.advisories[advisory_id]
        return advisory["ecosystem"], advisory["package"]

    def holds(self, deployment_id, advisory_id):
        package = self.package_of(advisory_id)
        version = self.deployments[deployment_id]["packages"].get(package)
        return version is not None and inside(package[0], version, self.advisories[advisory_id]["ranges"])

    def exposure(self, pair):
        advisory, package = self.advisories[pair[1]], self.package_of(pair[1])
        kept = self.exposures[pair]
        return {"deployment_id": pair[0], "advisory_id": pair[1], "ecosystem": package[0],
                "package": package[1], "version": self.deployments[pair[0]]["packages"][package],
                "opened_day": kept["opened_day"], "fix_by": kept["fix_by"],
                "exploited": advisory["exploited_day"] is not None,
                "overdue": self.day > kept["fix_by"]}

    def record(self, deployment_id):
        kept = self.deployments[deployment_id]
        return {"deployment_id": deployment_id, "team_id": kept["team_id"],
                "criticality": kept["criticality"], "windows": list(kept["windows"]),
                "packages": [{"ecosystem": package[0], "package": package[1],
                              "version": kept["packages"][package]}
                             for package in sorted(kept["packages"])],      # ecosystem, then package
                "last_scan_day": kept["last_scan_day"]}

    def listing(self, caller, kind, query):
        if "ecosystem" in query and (len(query["ecosystem"]) != 1 or query["ecosystem"][0] not in ECOSYSTEMS):
            raise bad()                          # "Any other value is 422" (empty too, R2-a)
        ecosystem = query["ecosystem"][0] if "ecosystem" in query else None
        if ecosystem is None:
            return super().listing(caller, kind, query)
        rest = query_without(query, "ecosystem")
        super().listing(caller, kind, rest)                  # the 422s and the 404 of the other parameters
        limit = int(query["limit"][0]) if "limit" in query else 100
        # every exposure the other parameters leave, then the ecosystem's, then the page
        pairs, after = [], rest.get("after", [None])[0]
        while True:
            page = dict(rest, limit=["500"])
            if after is not None:
                page["after"] = [after]
            status, body = super().listing(caller, kind, page)
            pairs += [(one["deployment_id"], one["advisory_id"]) for one in body["exposures"]]
            if not body["has_more"]:
                break
            after = "/".join(pairs[-1])
        pairs = [pair for pair in pairs if self.package_of(pair[1])[0] == ecosystem]
        return 200, {"exposures": [self.exposure(pair) for pair in pairs[:limit]],
                     "has_more": len(pairs) > limit}

    # ---- plans ----------------------------------------------------------------------------------
    def frozen(self, deployment_id, day):
        return any(start <= day <= until for start, until in self.freezes.get(deployment_id, ()))

    def closing(self, pair):
        """Texts of the released, not yanked versions newer than the one the deployment runs
        that lie outside every range of the advisory, oldest first."""
        package, ranges = self.package_of(pair[1]), self.advisories[pair[1]]["ranges"]
        runs = vkey(package[0], self.deployments[pair[0]]["packages"][package])
        return [text for key, text in sorted(self.releases.get(package, {}).items())
                if key > runs and package + (key,) not in self.yanked
                and not inside(package[0], text, ranges)]

    @staticmethod
    def slots_of(upgrades):
        """"Plans": one slot per upgrade of a plain package; one per package and version else."""
        shared = {(u["ecosystem"], u["package"], vkey(u["ecosystem"], u["version"]))
                  for u in upgrades if u["ecosystem"] != "plain"}
        return sum(1 for u in upgrades if u["ecosystem"] == "plain") + len(shared)

    def open_to_plan(self, pair, day):
        return (day % 7 in self.deployments[pair[0]]["windows"] and not self.frozen(pair[0], day)
                and bool(self.closing(pair)))

    def baseline(self, day, slots):
        """Stage 1 §14 as stage 2 "A starting policy" rewrites it."""
        listed = [pair for pair in self.exposures if self.open_to_plan(pair, day)]
        listed.sort(key=lambda pair: (-self.weight(pair, day), pair[0], pair[1]))
        upgrades, done = [], set()
        for pair in listed:                                  # "the walk goes on to the end of the list"
            package = self.package_of(pair[1])
            if (pair[0], package) in done:
                continue
            for text in self.closing(pair):                  # the oldest that closes and fits
                upgrade = {"deployment_id": pair[0], "ecosystem": package[0], "package": package[1],
                           "version": text}                  # the release as it was released
                if self.slots_of(upgrades + [upgrade]) <= slots:
                    upgrades.append(upgrade)
                    done.add((pair[0], package))
                    break
        return upgrades

    def judge(self, plan_body, day, slots):
        """Rules 3 and 4 of §1 as stage 2 writes them, for a plan the service made on this state
        (checked before the model makes its own plan for the day). Empty: lawful."""
        wrong = []
        if (not isinstance(plan_body, dict) or set(plan_body) != {"plan"}
                or not isinstance(plan_body["plan"], dict)
                or set(plan_body["plan"]) != {"day", "slots", "upgrades"}
                or not isinstance(plan_body["plan"]["upgrades"], list)):
            return ["the answer is not {plan: {day, slots, upgrades}}"]
        plan = plan_body["plan"]
        if (plan["day"], plan["slots"]) != (day, slots):
            wrong.append("day or slots are not the ones asked for")
        done, good = set(), []
        for upgrade in plan["upgrades"]:
            if (not isinstance(upgrade, dict)
                    or set(upgrade) != {"deployment_id", "ecosystem", "package", "version"}
                    or upgrade["ecosystem"] not in ECOSYSTEMS
                    or vkey(upgrade["ecosystem"], upgrade["version"]) is None):
                wrong.append(f"an upgrade is not {{deployment_id, ecosystem, package, version}}: {upgrade!r}")
                continue
            good.append(upgrade)
            package = (upgrade["ecosystem"], upgrade["package"])
            key = vkey(package[0], upgrade["version"])
            record = self.deployments.get(upgrade["deployment_id"])
            if record is None:
                wrong.append(f"rule 3: unknown deployment {upgrade!r}")
                continue
            if day % 7 not in record["windows"]:
                wrong.append(f"rule 3: the day is not in the windows of {upgrade!r}")
            if self.frozen(upgrade["deployment_id"], day):
                wrong.append(f"freezes: the deployment is frozen on day {day}: {upgrade!r}")
            runs = record["packages"].get(package)
            released = self.releases.get(package, {})
            if runs is None:
                wrong.append(f"rule 3: the deployment does not run the package of {upgrade!r}")
            elif key not in released or not key > vkey(package[0], runs):
                wrong.append(f"rule 3: not a released version newer than {runs}: {upgrade!r}")
            elif package + (key,) in self.yanked:
                wrong.append(f"yanks: an upgrade to a yanked release: {upgrade!r}")
            elif released[key] != upgrade["version"]:
                wrong.append(f"R2-b: the release was released as {released[key]!r}: {upgrade!r}")
            if (upgrade["deployment_id"], package) in done:
                wrong.append(f"rule 3: a second upgrade for {upgrade!r}")
            done.add((upgrade["deployment_id"], package))
        taken = self.slots_of(good)
        if taken > slots:
            wrong.append(f"rule 3: the upgrades take {taken} slots, more than {slots}")
        if taken < slots:
            for pair in sorted(self.exposures):
                package = self.package_of(pair[1])
                if (pair[0], package) not in done and self.open_to_plan(pair, day):
                    wrong.append(f"rule 4: {taken} slots taken of {slots}, yet {pair[0]} {package[0]} "
                                 f"{package[1]} -> {self.closing(pair)[0]} would close {pair[1]}")
                    break
        return wrong


def query_without(query, name):
    return {other: values for other, values in query.items() if other != name}


def older(ecosystem, *texts):
    """True when the texts are strictly older to newer, left to right."""
    keys = [vkey(ecosystem, text) for text in texts]
    return None not in keys and all(a < b for a, b in zip(keys, keys[1:]))


def same(ecosystem, *texts):
    keys = [vkey(ecosystem, text) for text in texts]
    return None not in keys and all(a == keys[0] for a in keys)


def self_check():
    """Worked by hand from the stage-2 text."""
    for ecosystem, texts in (("plain", ["1.4.0", "0.0.0"]), ("wren", ["1.4.0", "1.4.0-rc.2", "1.4.0+exp.7",
                                                                      "1.4.0-rc.2+exp.7", "1.0.0-0", "1.0.0+007"]),
                             ("heron", ["2.0", "1.4.2", "1!0.3", "2.0rc1", "2.0.post3", "3.1.dev0", "1.2.3.4.5"]),
                             ("crane", ["1.2", "1.2-3", "2:0.9~rc1-1", "1.10+dfsg.1", "007", "1.2."])):
        for one in texts:
            assert vkey(ecosystem, one) is not None, (ecosystem, one)
    for ecosystem, texts in (("plain", ["1.0", "01.0.0", "1.0.0-rc1", "1.0.1234567890", "1.0.0\n"]),
                             ("wren", ["1.0.0-", "1.0.0-01", "1.0.0-a..b", "1.0.0+", "1.0", "1.0.0-a_b", "1.0.0+a+b"]),
                             ("heron", ["1.2.3.4.5.6", "2.0rc", "2.0.rc1", "2.0post1", "2.0a1.post2", "!2.0", "01.0",
                                        "2.0c1", "x" * 65]),
                             ("crane", ["a1", "1:", "1.2-", "1.2-3-4", "01:1.2", "1.0000000001", "1_2", ":1.2",
                                        "1." + "1" * 63])):
        for one in texts:
            assert vkey(ecosystem, one) is None, (ecosystem, one)
    assert older("plain", "1.9.0", "1.10.0")
    assert older("wren", "1.0.0-alpha", "1.0.0-alpha.beta", "1.0.0-alpha.1", "1.0.0-beta", "1.0.0-rc.2",
                 "1.0.0-rc.10", "1.0.0-1", "1.0.0", "1.0.1-0")
    assert same("wren", "1.4.0", "1.4.0+exp.7") and same("wren", "1.4.0-rc.2", "1.4.0-rc.2+x")
    assert older("heron", "2.0.dev1", "2.0a1", "2.0a2", "2.0b1", "2.0rc1", "2.0", "2.0.post3", "2.0.1", "1!0.3")
    assert same("heron", "2.0", "2.0.0", "0!2", "2.0.0.0.0") and older("heron", "3.1.dev0", "3.1.dev1")
    assert older("crane", "1.2~rc1", "1.2", "1.2-1", "1.2a", "1.2.1", "1.2+b", "1.10", "1:0.1")
    assert same("crane", "1.2", "1.2-0", "0:1.2", "1.02", "1.2-00") and same("crane", "1.2.", "1.2.0")
    assert older("crane", "1.2-1~", "1.2-1", "1.2-1a", "1.2-1.", "1.2-1+") and older("crane", "1.2B", "1.2a")

    model, count = Model(), [0]

    def send(method, path, token, body=None):
        count[0] += 1
        raw = None if body is None else json.dumps(body).encode()
        return model.handle(method, path, token, f"k{count[0]}", raw)

    fleet = {"teams": [{"team_id": "t1", "token": "T"}, {"team_id": "t2", "token": "U"}],
             "deployments": [{"deployment_id": f"d{n}", "team_id": "t1" if n < 4 else "t2", "criticality": 3,
                              "windows": [0, 1, 2, 3, 4, 5, 6]} for n in range(1, 5)],
             "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
    assert send("POST", "/_test/reset", None, fleet) == (204, None)
    for ecosystem, text in (("heron", "1.0"), ("heron", "2.0"), ("heron", "2.1"), ("crane", "1.0"), ("crane", "2.0")):
        assert send("POST", "/releases", "F", {"ecosystem": ecosystem, "package": "libz", "version": text,
                                               "day": 0})[0] == 201
    assert send("POST", "/releases", "F", {"ecosystem": "heron", "package": "libz", "version": "2.0.0",
                                           "day": 0})[1]["error"]["code"] == "already_released"
    assert send("POST", "/releases", "F", {"ecosystem": None, "package": "libz", "version": "1.0.0",
                                           "day": 0})[0] == 422
    for advisory_id, ecosystem, fixed in (("H1", "heron", "2.0"), ("H2", "heron", "2.1"), ("C1", "crane", "2.0")):
        assert send("POST", "/advisories", "F", {"advisory_id": advisory_id, "ecosystem": ecosystem,
                                                 "package": "libz", "severity": 75, "likelihood": 120, "day": 0,
                                                 "ranges": [{"introduced": None, "fixed": fixed}]})[0] == 201
    for deployment_id in ("d1", "d2", "d3"):
        assert send("POST", f"/deployments/{deployment_id}/scans", "S", {"day": 0, "packages": [
            {"ecosystem": "heron", "package": "libz", "version": "1.0"}]})[0] == 200
    got = send("POST", "/deployments/d4/scans", "S", {"day": 0, "packages": [
        {"ecosystem": "heron", "package": "libz", "version": "2.0.0"},
        {"ecosystem": "crane", "package": "libz", "version": "1.0"}]})
    assert got[1]["deployment"]["packages"] == [
        {"ecosystem": "crane", "package": "libz", "version": "1.0"},
        {"ecosystem": "heron", "package": "libz", "version": "2.0.0"}], got
    assert send("GET", "/exposures?ecosystem=crane", "O")[1]["exposures"] == [
        {"deployment_id": "d4", "advisory_id": "C1", "ecosystem": "crane", "package": "libz", "version": "1.0",
         "opened_day": 0, "fix_by": 30, "exploited": False, "overdue": False}]
    assert send("GET", "/exposures?ecosystem=", "O")[0] == 422
    assert len(send("GET", "/exposures", "O")[1]["exposures"]) == 8      # d1..d3: H1, H2; d4: H2, C1
    # all weights are equal: d1/H1 first takes 2.0 (slot 1); d1/H2 has its upgrade; d2, d3 share 2.0;
    # d4/C1 takes crane 2.0 (slot 2); d4/H2 needs 2.1, a third slot: passed over with 2 slots
    plan = send("POST", "/plans", "O", {"day": 0, "slots": 2})[1]["plan"]["upgrades"]
    assert plan == [{"deployment_id": d, "ecosystem": "heron", "package": "libz", "version": "2.0"}
                    for d in ("d1", "d2", "d3")] + [
        {"deployment_id": "d4", "ecosystem": "crane", "package": "libz", "version": "2.0"}], plan
    assert Model.slots_of(plan + [{"deployment_id": "d4", "ecosystem": "heron", "package": "libz",
                                   "version": "2.1"}]) == 3                 # the example of "Plans"
    assert send("POST", "/yanks", "F", {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 9}) == (
        200, {"yank": {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 9}})
    assert send("POST", "/yanks", "F", {"ecosystem": "heron", "package": "libz", "version": "0!2",
                                        "day": 9})[1]["error"]["code"] == "already_yanked"
    assert send("POST", "/yanks", "F", {"package": "libz", "version": "2.0.0",
                                        "day": 9})[1]["error"]["code"] == "unknown_release"
    assert send("POST", "/freezes", "T", {"deployment_id": "d4", "from": 12, "until": 15, "day": 10})[0] == 404
    assert send("POST", "/freezes", "T", {"deployment_id": "d1", "from": 9, "until": 15, "day": 10})[0] == 422
    assert send("POST", "/freezes", "T", {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}) == (
        201, {"freeze": {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}})
    # day 12: d1 frozen; 2.0 yanked, so d2 and d3 move to 2.1 (one slot); d4/H2 shares it
    plan = send("POST", "/plans", "O", {"day": 12, "slots": 1})[1]["plan"]["upgrades"]
    assert plan == [{"deployment_id": d, "ecosystem": "heron", "package": "libz", "version": "2.1"}
                    for d in ("d2", "d3", "d4")], plan
    assert model.judge({"plan": {"day": 13, "slots": 1, "upgrades": plan}}, 13, 1) == []
    assert model.judge({"plan": {"day": 13, "slots": 1, "upgrades": plan[:2]}}, 13, 1) == []   # the slot is taken
    assert "rule 4" in model.judge({"plan": {"day": 13, "slots": 2, "upgrades": []}}, 13, 2)[0]
    old = model_s1.Model()
    assert old.handle("POST", "/_test/reset", None, None, json.dumps(fleet).encode()) == (204, None)
    first = old.handle("POST", "/releases", "F", "r1", b'{"package": "libz", "version": "1.0.0", "day": 2}')
    assert old.handle("POST", "/deployments/d1/scans", "S", "s1",
                      b'{"day": 3, "packages": [{"package": "libz", "version": "1.0.0"}]}')[0] == 200
    new = Model.from_stage_1(old)
    assert new.handle("POST", "/releases", "F", "r1", b'{"package": "libz", "version": "1.0.0", "day": 2}') == first
    assert new.handle("GET", "/deployments/d1", "O")[1]["deployment"]["packages"] == [
        {"ecosystem": "plain", "package": "libz", "version": "1.0.0"}]
    assert new.handle("POST", "/releases", "F", "r2", b'{"package": "libz", "version": "1.0.0", "day": 2}')[0] == 409
    assert new.handle("POST", "/releases", "F", "r3", b'{"package": "libz", "version": "1.0.0", "day": 3}')[1] == {
        "error": {"code": "already_released", "message": "already_released"}}
    print("model self-check ok")


if __name__ == "__main__":
    self_check()
