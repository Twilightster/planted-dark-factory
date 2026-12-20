"""Stage 2 acceptance tests: the one way these tests reach the service.

Everything of tests/stage-1/api.py (the HTTP calls with their time limits, fleet F, the test
case base) plus the stage-2 requests: packages in an ecosystem, yanks, freezes. Standard
library only. The service is reached at BASE_URL.

Run:  python tests/stage-2/local.py [--src stage-2]
"""
from __future__ import annotations

import copy
import importlib.util
import itertools
import pathlib
import sys

_S1 = pathlib.Path(__file__).resolve().parents[1] / "stage-1" / "api.py"
_spec = importlib.util.spec_from_file_location("api_s1", _S1)
s1 = importlib.util.module_from_spec(_spec)
sys.modules["api_s1"] = s1
_spec.loader.exec_module(s1)

from api_s1 import (AUTO, FEED, OPS, SCANNER, T1, T2, Resp, call, exposures, flag, fleet,  # noqa: E402,F401
                    get, give_token, change, new_key, plan, post, reset)

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
EVERY_DAY = [0, 1, 2, 3, 4, 5, 6]
_ids = itertools.count(1)


def fleet_g() -> dict:
    """Fleet G of RULES.md: four deployments, every day a window."""
    return copy.deepcopy({
        "teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": EVERY_DAY},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": EVERY_DAY},
            {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": EVERY_DAY},
            {"deployment_id": "d4", "team_id": "t2", "criticality": 2, "windows": EVERY_DAY},
        ],
        "feed_token": FEED, "scanner_token": SCANNER, "ops_token": OPS,
    })


def named(ecosystem, package, version=None) -> dict:
    """A body that names a package; ecosystem None leaves the field out (so: plain)."""
    body = {"package": package}
    if ecosystem is not None:
        body["ecosystem"] = ecosystem
    if version is not None:
        body["version"] = version
    return body


def release(ecosystem, package, version, day=0, token=FEED, **more) -> Resp:
    return post("/releases", token, dict(named(ecosystem, package, version), day=day), **more)


def rng(introduced, fixed) -> dict:
    return {"introduced": introduced, "fixed": fixed}


def advisory_body(advisory_id, ecosystem, package, ranges, day=0, severity=75, **fields):
    body = dict(named(ecosystem, package), advisory_id=advisory_id, ranges=ranges,
                severity=severity, likelihood=120, day=day)
    body.update(fields)
    return body


def advise(advisory_id, ecosystem, package, ranges, day=0, severity=75, token=FEED, key=AUTO,
           **fields) -> Resp:
    return post("/advisories", token,
                advisory_body(advisory_id, ecosystem, package, ranges, day, severity, **fields),
                key=key)


def scan(deployment_id, day, entries, token=SCANNER, **more) -> Resp:
    """`entries` is a list of (ecosystem, package, version) or of ready dicts."""
    packages = [one if isinstance(one, dict) else named(*one) for one in entries]
    return post(f"/deployments/{deployment_id}/scans", token,
                {"day": day, "packages": packages}, **more)


def yank(ecosystem, package, version, day, token=FEED, **more) -> Resp:
    return post("/yanks", token, dict(named(ecosystem, package, version), day=day), **more)


def freeze(deployment_id, start, until, day, token=OPS, **more) -> Resp:
    return post("/freezes", token,
                {"deployment_id": deployment_id, "from": start, "until": until, "day": day},
                **more)


def up(deployment_id, ecosystem, package, version) -> dict:
    """One upgrade of a plan."""
    return {"deployment_id": deployment_id, "ecosystem": ecosystem, "package": package,
            "version": version}


class Case(s1.Case):
    """A test case that starts from fleet F, freshly reset (FLEET = fleet_g for fleet G)."""

    FLEET = staticmethod(fleet)

    def setUp(self):
        got = reset(self.FLEET())
        self.assertEqual(got.status, 204, f"POST /_test/reset answered {got!r}")

    def ok(self, got: Resp, want: int = 201, why: str = "") -> Resp:
        return self.status(got, want, why)

    def refused(self, got: Resp, why: str = "") -> Resp:
        return self.error(got, 422, "validation_failed", why)

    def upgrades(self, got: Resp, why: str = "") -> list:
        self.status(got, 201, why)
        return got.json["plan"]["upgrades"]

    # version text and order, seen through an advisory's range (§3: "When both are versions,
    # `introduced` is older than `fixed`", otherwise 422) --------------------------------

    def bounds(self, ecosystem, introduced, fixed) -> Resp:
        return advise(f"V-{next(_ids)}", ecosystem, "vpkg", [rng(introduced, fixed)])

    def is_version(self, ecosystem, text):
        self.ok(self.bounds(ecosystem, text, None), 201,
                f"{ecosystem}: {text!r} is a version, as a range's introduced")

    def not_version(self, ecosystem, text):
        self.refused(self.bounds(ecosystem, text, None),
                     f"{ecosystem}: {text!r} is not a version, as a range's introduced")

    def older(self, ecosystem, old, new):
        self.ok(self.bounds(ecosystem, old, new), 201,
                f"{ecosystem}: {old!r} is older than {new!r}, range [{old}, {new})")
        self.refused(self.bounds(ecosystem, new, old),
                     f"{ecosystem}: {new!r} is not older than {old!r}, range [{new}, {old})")

    def same(self, ecosystem, one, other):
        self.is_version(ecosystem, one)
        self.is_version(ecosystem, other)
        for a, b in ((one, other), (other, one)):
            self.refused(self.bounds(ecosystem, a, b),
                         f"{ecosystem}: {a!r} and {b!r} are the same version, range [{a}, {b})")

    def chain(self, ecosystem, versions):
        """`versions` strictly oldest to newest: every pair is checked, neighbours both ways."""
        for at, old in enumerate(versions):
            for to in range(at + 1, len(versions)):
                new = versions[to]
                with self.subTest(ecosystem=ecosystem, older=old, newer=new):
                    if to == at + 1:
                        self.older(ecosystem, old, new)
                    else:
                        self.ok(self.bounds(ecosystem, old, new), 201,
                                f"{ecosystem}: {old!r} is older than {new!r}")
