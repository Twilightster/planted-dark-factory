"""Everything the service knows, held in memory. The store keeps it on disk.

A change reaches the state only as an op (a small dict) through apply(), both when a
request is accepted and when the journal is replayed at start, so the two cannot differ.
"""
import bisect
import hashlib
import json

from . import exposures, requires, versions

FORMAT = "exposure-state/3"


def body_hash(body):
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class State:
    def __init__(self):
        self.reset_doc = None    # the reset body as it was accepted
        self.teams = []          # team ids, in reset order
        self.deployments = {}    # deployment_id -> record
        self.tokens = {}         # live token -> caller ("feed", "scanner", "ops", "team:<id>")
        self.held = set()        # every token any caller holds or has held
        self.day = 0             # highest accepted day
        self.idem = {}           # (caller, key) -> [path, body hash, status, response body]
        self.token_log = []      # every new token given: op dicts
        self.releases = {}       # package key -> {version as released: release day}
        self.rel_text = {}       # package key -> {version key: version as released}, derived
        self.requires = {}       # package key -> {version as released: its requirements as published}, none left out
        self.req_keys = {}       # package key -> {version key: [(required package key, low, high)]}, derived
        self.reach_at = {}       # deployment_id -> requires.Reach of what it runs now, derived
        self.req_by = {}         # package key -> the packages with a release that requires it, derived
        self.advisories = {}     # advisory_id -> advisory record
        self.by_package = {}     # package -> [advisory_id], derived
        self.sorted_rel = {}     # package -> [(version key, version)] oldest first, derived
        self.range_keys = {}     # advisory_id -> ranges in comparable form, derived
        self.close_cache = {}    # package -> {(advisory_id, running): closing version}, derived
        self.range_mark = {}     # package -> times an advisory on it was amended or withdrawn, derived
        self.live_rel = {}       # package -> [(version key, version)] oldest first, yanked ones left out, derived
        self.yanks = []          # [package key, version as released, day], in the order they came
        self.yanked = {}         # package key -> {version key of a yanked release}, derived
        self.freezes = []        # [deployment_id, from, until, day], in the order they came
        self.frozen = {}         # deployment_id -> [(from, until)], derived
        self.change_log = []     # every change: op dicts
        self.open = {}           # deployment_id -> {advisory_id: [opened_day, fix_by]}
        self.closed = []         # [deployment_id, advisory_id, opened_day, fix_by, closed_day]
        self.closed_of = {}      # deployment_id -> its entries of closed, derived
        self.floor = 0           # the lowest day whose end can be read: above 0 after an older service's export
        self.past = {}           # day -> past.Day of the days read lately, derived
        self.sums = {}           # day -> the summary of that earlier day once worked out, derived
        self.plans = {}          # day -> plan
        self.figures = 0         # counts the changes GET /summary can see, apart from the day
        self.summary_at = None   # ((figures, day), summary) of the last GET /summary, derived

    # ---- reset -------------------------------------------------------------------
    @classmethod
    def from_reset(cls, doc):
        s = cls()
        s.reset_doc = doc
        for t in doc["teams"]:
            s.teams.append(t["team_id"])
            s.tokens[t["token"]] = "team:" + t["team_id"]
        for role in ("feed", "scanner", "ops"):
            s.tokens[doc[role + "_token"]] = role
        s.held = set(s.tokens)
        for d in doc["deployments"]:
            s.deployments[d["deployment_id"]] = {
                "team_id": d["team_id"], "criticality": d["criticality"],
                "windows": list(d["windows"]), "packages": {}, "last_scan_day": None,
                # each scan with what it changed: [day, {package: version, or None when it left}]
                "scans": [],
                # each value with the day it holds from: [day, criticality, windows]
                "history": [[0, d["criticality"], list(d["windows"])]]}
        return s

    # ---- callers -----------------------------------------------------------------
    def caller_of(self, token):
        return self.tokens.get(token) if token is not None else None

    def has_team(self, team_id):
        return team_id in self.teams

    # ---- ops ---------------------------------------------------------------------
    def apply(self, op):
        getattr(self, "_op_" + op["t"])(op)
        if op["day"] > self.day:
            self.day = op["day"]

    def _op_token(self, op):
        caller = op["caller"]
        for tok in [t for t, c in self.tokens.items() if c == caller]:
            del self.tokens[tok]
        self.tokens[op["token"]] = caller
        self.held.add(op["token"])
        self.token_log.append(op)

    def _op_release(self, op):
        self.releases.setdefault(op["package"], {})[op["version"]] = op["day"]
        vkey = versions.key(op["package"], op["version"])
        self.rel_text.setdefault(op["package"], {})[vkey] = op["version"]
        bisect.insort(self.sorted_rel.setdefault(op["package"], []), (vkey, op["version"]))
        bisect.insort(self.live_rel.setdefault(op["package"], []), (vkey, op["version"]))
        self.close_cache.pop(op["package"], None)  # a new release can change which version closes
        if op.get("requires"):
            self.requires.setdefault(op["package"], {})[op["version"]] = op["requires"]
            self.req_keys.setdefault(op["package"], {})[vkey] = requires.keys(op["package"], op["requires"])
            self._required_by(op["package"], self.req_keys[op["package"]][vkey])

    def _op_advisory(self, op):
        adv = dict(op["advisory"])
        self.advisories[adv["advisory_id"]] = adv
        self._index_advisory(adv)
        exposures.after_advisory(self, adv["advisory_id"], op["day"])

    def _index_advisory(self, adv):
        """A withdrawn advisory covers nothing: it is on no package's list and has no ranges to lie in."""
        adv.setdefault("amended_day", None)   # a record written before stage 4
        adv.setdefault("withdrawn_day", None)
        listed = self.by_package.setdefault(adv["package"], [])
        if adv["withdrawn_day"] is None:
            if adv["advisory_id"] not in listed:
                listed.append(adv["advisory_id"])
            self.range_keys[adv["advisory_id"]] = versions.range_keys(adv["package"], adv["ranges"])
        else:
            if adv["advisory_id"] in listed:
                listed.remove(adv["advisory_id"])
            self.range_keys[adv["advisory_id"]] = []

    def _op_amendment(self, op):
        adv = self.advisories[op["advisory_id"]]
        if "ranges" in op:
            adv["ranges"] = op["ranges"]
        if "severity" in op:
            adv["severity"] = op["severity"]
        adv["amended_day"] = op["day"]
        self._covers_anew(adv, op["day"])

    def _op_withdrawal(self, op):
        adv = self.advisories[op["advisory_id"]]
        adv["withdrawn_day"] = op["day"]
        self._covers_anew(adv, op["day"])

    def _covers_anew(self, adv, day):
        """What an advisory covers or weighs changed: everything worked out from it goes."""
        self._index_advisory(adv)
        self.close_cache.pop(adv["package"], None)
        self.range_mark[adv["package"]] = self.range_mark.get(adv["package"], 0) + 1
        self.figures += 1
        exposures.after_amendment(self, adv["advisory_id"], day)

    def released_as(self, package, version):
        """The text this version of the package was released under, or None: the same version, however written."""
        return self.rel_text.get(package, {}).get(versions.key(package, version))

    def _op_yank(self, op):
        self.yanks.append([op["package"], op["version"], op["day"]])
        self._index_yank(op["package"], op["version"])

    def _index_yank(self, package, version):
        """A yanked release stays released; plans stop seeing it."""
        vkey = versions.key(package, version)
        self.yanked.setdefault(package, set()).add(vkey)
        self.live_rel[package] = [r for r in self.live_rel.get(package, []) if r[0] != vkey]
        self.close_cache.pop(package, None)

    def is_yanked(self, package, version):
        return versions.key(package, version) in self.yanked.get(package, ())

    def _op_freeze(self, op):
        self.freezes.append([op["deployment_id"], op["from"], op["until"], op["day"]])
        self.frozen.setdefault(op["deployment_id"], []).append((op["from"], op["until"]))

    def frozen_on(self, dep_id, day):
        """Frozen on every day from `from` to `until` of each of its freezes, both ends included."""
        return any(first <= day <= last for first, last in self.frozen.get(dep_id, ()))

    def _op_exploited(self, op):
        self.advisories[op["advisory_id"]]["exploited_day"] = op.get("since", op["day"])
        self.figures += 1
        if "since" in op:   # stage 4: it counts from an earlier day, so days already read change
            self.past.clear()
            self.sums.clear()

    def _op_scan(self, op):
        d = self.deployments[op["deployment_id"]]
        before = d["packages"]
        now = d["packages"] = dict(op["packages"])
        d["last_scan_day"] = op["day"]
        changes = {package: version for package, version in now.items() if before.get(package) != version}
        changes.update((package, None) for package in before if package not in now)
        d["scans"].append([op["day"], changes])
        self.reach_at.pop(op["deployment_id"], None)
        exposures.after_scan(self, op["deployment_id"], before, op["day"])

    def _op_plan(self, op):
        self.plans[op["day"]] = {"day": op["day"], "slots": op["slots"], "upgrades": op["upgrades"]}

    def _op_change(self, op):
        d = self.deployments[op["deployment_id"]]
        if "criticality" in op:
            d["criticality"] = op["criticality"]
            self.figures += 1
        if "windows" in op:
            d["windows"] = list(op["windows"])
        d["history"].append([op["day"], d["criticality"], list(d["windows"])])
        self.change_log.append(op)

    def values_on(self, dep_id, day):
        """(criticality, windows) the deployment has on a day: the last change at or before it."""
        best = self.deployments[dep_id]["history"][0]
        for entry in self.deployments[dep_id]["history"]:
            if entry[0] <= day:
                best = entry
        return best[1], best[2]

    def remember(self, caller, key, path, bhash, status, resp):
        self.idem[(caller, key)] = [path, bhash, status, resp]

    def replay(self, entry):
        if entry.get("op") is not None:
            self.apply(entry["op"])
        i = entry.get("idem")
        if i is not None:
            self.remember(*i)

    # ---- document (snapshot and export) --------------------------------------------
    def _required_by(self, package, listed):
        for required, _, _ in listed:
            self.req_by.setdefault(required, set()).add(package)

    def to_doc(self):
        return {
            "format": FORMAT,
            "reset": self.reset_doc,
            "deployments": self.deployments,
            "tokens": self.tokens,
            "held": sorted(self.held),
            "day": self.day,
            "floor": self.floor,
            "idem": [[c, k] + rec for (c, k), rec in self.idem.items()],
            "token_log": self.token_log,
            "releases": self.releases,
            "requires": self.requires,
            "advisories": self.advisories,
            "change_log": self.change_log,
            "open": self.open,
            "closed": self.closed,
            "plans": [self.plans[d] for d in sorted(self.plans)],
            "yanks": self.yanks,
            "freezes": self.freezes,
        }

    @classmethod
    def from_doc(cls, doc):
        """Rebuild a state from to_doc() output. Raises on anything else."""
        if type(doc) is not dict or doc.get("format") != FORMAT:
            raise ValueError("not a state document")
        s = cls()
        s.reset_doc = doc["reset"]
        if s.reset_doc is not None:
            s.teams = [t["team_id"] for t in s.reset_doc["teams"]]
        s.deployments = dict(doc["deployments"])
        if any(type(dep["scans"]) is not list for dep in s.deployments.values()):
            raise ValueError("bad scans")
        s.tokens = dict(doc["tokens"])
        s.held = set(doc["held"])
        s.day = doc["day"]
        s.floor = doc["floor"]
        if type(s.day) is not int or type(s.floor) is not int or not 0 <= s.floor <= s.day:
            raise ValueError("bad day")
        for c, k, path, bhash, status, resp in doc["idem"]:
            s.idem[(c, k)] = [path, bhash, status, resp]
        s.token_log = list(doc["token_log"])
        s.releases = dict(doc["releases"])
        s.advisories = dict(doc["advisories"])
        for adv in s.advisories.values():
            s._index_advisory(adv)
        for package, released in s.releases.items():
            s.sorted_rel[package] = sorted((versions.key(package, v), v) for v in released)
            s.rel_text[package] = {vkey: v for vkey, v in s.sorted_rel[package]}
            s.live_rel[package] = list(s.sorted_rel[package])
        s.requires = {package: dict(mine) for package, mine in doc.get("requires", {}).items()}
        for package, mine in s.requires.items():
            s.req_keys[package] = {versions.key(package, v): requires.keys(package, listed) for v, listed in mine.items()}
            for listed in s.req_keys[package].values():
                s._required_by(package, listed)
        for package, version, day in doc.get("yanks", []):
            s.yanks.append([package, version, day])
            s._index_yank(package, version)
        for dep_id, first, last, day in doc.get("freezes", []):
            s.freezes.append([dep_id, first, last, day])
            s.frozen.setdefault(dep_id, []).append((first, last))
        s.change_log = list(doc["change_log"])
        s.open = {dep: dict(mine) for dep, mine in doc["open"].items()}
        s.closed = list(doc["closed"])
        for entry in s.closed:
            s.closed_of.setdefault(entry[0], []).append(entry)
        s.plans = {p["day"]: p for p in doc["plans"]}
        return s
