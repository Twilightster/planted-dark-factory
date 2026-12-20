"""Stage 3 acceptance tests: the one way these tests reach the service.

Everything of tests/stage-2/api.py (and through it tests/stage-1/api.py: the HTTP calls with
their time limits, fleets F and G, the test case base) plus the stage-3 requests: a release
with `requires`, `via` on an exposure, `as_of` on the three reads. Standard library only. The
service is reached at BASE_URL.

Run:  python tests/stage-3/local.py [--src stage-3]
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import urllib.parse

_S2 = pathlib.Path(__file__).resolve().parents[1] / "stage-2" / "api.py"
_spec = importlib.util.spec_from_file_location("api_s2", _S2)
s2 = importlib.util.module_from_spec(_spec)
sys.modules["api_s2"] = s2
_spec.loader.exec_module(s2)

from api_s2 import (AUTO, ECOSYSTEMS, EVERY_DAY, FEED, OPS, SCANNER, T1, T2, Resp,  # noqa: E402,F401
                    advise, advisory_body, call, change, exposures, flag, fleet, fleet_g,
                    freeze, get, give_token, named, new_key, plan, post, reset, rng, scan, up,
                    yank)

BASELINE = os.environ.get("PLAN_POLICY") == "baseline"
ROW_FIELDS = {"deployment_id", "advisory_id", "ecosystem", "package", "version", "via",
              "opened_day", "fix_by", "exploited", "overdue"}


def req(package, introduced=None, fixed=None) -> dict:
    """One requirement: `package` at a version inside [introduced, fixed)."""
    return {"package": package, "range": rng(introduced, fixed)}


def release(ecosystem, package, version, day=0, requires=None, token=FEED, **more) -> Resp:
    """A release; `requires` None leaves the field out."""
    body = dict(named(ecosystem, package, version), day=day)
    if requires is not None:
        body["requires"] = requires
    return post("/releases", token, body, **more)


def record(ecosystem, package, version, day=0, requires=()) -> dict:
    """The release record the text gives for such a release."""
    return {"release": {"ecosystem": ecosystem or "plain", "package": package,
                        "version": version, "day": day, "requires": list(requires)}}


def query(path, token=OPS, **params) -> Resp:
    text = urllib.parse.urlencode(params)
    return get(path + (f"?{text}" if text else ""), token)


def l1(day=0, advisory_id="L1", ecosystem="wren", fixed="1.1.0", **fields) -> Resp:
    """Advisory L1 of RULES.md: libz below 1.1.0, severity 75."""
    return advise(advisory_id, ecosystem, "libz", [rng(None, fixed)], day, **fields)


class Case(s2.Case):
    """A test case that starts from fleet G, freshly reset."""

    FLEET = staticmethod(fleet_g)
    ECO = "wren"

    def released(self, *items, ecosystem=None, day=0):
        """Each item is (package, version) or (package, version, requires); every one 201."""
        ecosystem = ecosystem or self.ECO
        for item in items:
            package, version = item[0], item[1]
            requires = item[2] if len(item) > 2 else None
            self.ok(release(ecosystem, package, version, day, requires), 201,
                    f"release {ecosystem} {package} {version} requiring {requires}")

    def runs(self, deployment_id, day, *items, ecosystem=None):
        """A scan: each item is (package, version) in the case's ecosystem, or a full triple."""
        ecosystem = ecosystem or self.ECO
        entries = [item if len(item) == 3 else (ecosystem,) + tuple(item) for item in items]
        self.ok(scan(deployment_id, day, entries), 200, f"scan {deployment_id} day {day} {entries}")

    def row(self, deployment_id, advisory_id, token=OPS, **params) -> dict:
        """The one open exposure of this deployment and advisory."""
        rows = [one for one in self.open_exposures(token, **params)
                if (one["deployment_id"], one["advisory_id"]) == (deployment_id, advisory_id)]
        self.assertEqual(len(rows), 1, f"one open exposure ({deployment_id},{advisory_id}) "
                                       f"with {params} -> {rows}")
        return rows[0]

    def via(self, deployment_id, advisory_id, **params) -> list:
        row = self.row(deployment_id, advisory_id, **params)
        self.assertIn("via", row, f"every exposure carries `via` -> {row}")
        return row["via"]

    def plan_set(self, got: Resp, why: str = "") -> list:
        """A plan's upgrades as a sorted list, so that two sets compare equal."""
        return sorted(self.upgrades(got, why),
                      key=lambda one: (one["deployment_id"], one["ecosystem"], one["package"],
                                       one["version"]))


def ups(*items, ecosystem="wren") -> list:
    """Upgrades (deployment, package, version) as `Case.plan_set` returns them."""
    return sorted((up(d, ecosystem, p, v) for d, p, v in items),
                  key=lambda one: (one["deployment_id"], one["ecosystem"], one["package"],
                                   one["version"]))
