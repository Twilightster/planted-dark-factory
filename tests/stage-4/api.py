"""Stage 4 acceptance tests: the one way these tests reach the service.

Everything of tests/stage-3/api.py (and through it stages 2 and 1: the HTTP calls with their
time limits, fleet G, the test case base) plus the stage-4 requests: amendments, withdrawals,
a flag with `since`, late scans, `known` on the reads, acceptances. Standard library only. The
service is reached at BASE_URL.

Run:  python tests/stage-4/local.py [--src stage-4]
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

_S3 = pathlib.Path(__file__).resolve().parents[1] / "stage-3" / "api.py"
_spec = importlib.util.spec_from_file_location("api_s3", _S3)
s3 = importlib.util.module_from_spec(_spec)
sys.modules["api_s3"] = s3
_spec.loader.exec_module(s3)

from api_s3 import (AUTO, BASELINE, EVERY_DAY, FEED, OPS, SCANNER, T1, T2, Resp, advise,  # noqa: E402,F401
                    call, change, exposures, flag, fleet_g, freeze, get, give_token, named,
                    new_key, plan, post, query, release, req, reset, rng, scan, up, ups, yank)

ROW_FIELDS = set(s3.ROW_FIELDS) | {"accepted_until"}
NOTHING = {"exposures": [], "has_more": False}
BELOW_110 = [rng(None, "1.1.0")]


def a1(day=3, advisory_id="A1", key=AUTO, **fields) -> Resp:
    """Advisory A1 of RULES.md: wren libz below 1.1.0, severity 75, likelihood 120, day 3."""
    return advise(advisory_id, "wren", "libz", BELOW_110, day, key=key, **fields)


def a1_record(**changes) -> dict:
    """The record of A1 as published; `changes` are the fields that differ."""
    record = {"advisory_id": "A1", "ecosystem": "wren", "package": "libz",
              "ranges": [rng(None, "1.1.0")], "severity": 75, "likelihood": 120,
              "published_day": 3, "exploited_day": None, "amended_day": None,
              "withdrawn_day": None}
    record.update(changes)
    return record


def amend(advisory_id, day, token=FEED, key=AUTO, **fields) -> Resp:
    return post(f"/advisories/{advisory_id}/amendments", token, {"day": day, **fields}, key=key)


def withdraw(advisory_id, day, token=FEED, key=AUTO, **fields) -> Resp:
    return post(f"/advisories/{advisory_id}/withdrawal", token, {"day": day, **fields}, key=key)


def flag_since(advisory_id, day, since, token=FEED, key=AUTO) -> Resp:
    return post(f"/advisories/{advisory_id}/exploited", token, {"day": day, "since": since},
                key=key)


def accept(deployment_id, advisory_id, until, day, token=OPS, key=AUTO, **fields) -> Resp:
    body = {"deployment_id": deployment_id, "advisory_id": advisory_id, "until": until,
            "day": day}
    body.update(fields)
    return post("/acceptances", token, body, key=key)


def acceptance(deployment_id, advisory_id, start, until) -> dict:
    return {"acceptance": {"deployment_id": deployment_id, "advisory_id": advisory_id,
                           "from": start, "until": until}}


def xrow(deployment_id, version, opened_day, fix_by, exploited=False, overdue=False,
         accepted_until=None, advisory_id="A1") -> dict:
    """An exposure row of wren libz, as RULES.md writes it."""
    return {"deployment_id": deployment_id, "advisory_id": advisory_id, "ecosystem": "wren",
            "package": "libz", "version": version, "via": ["libz"], "opened_day": opened_day,
            "fix_by": fix_by, "exploited": exploited, "overdue": overdue,
            "accepted_until": accepted_until}


def totals(day, open_exposures=0, overdue=0, exploited_open=0, risk=0) -> dict:
    return {"day": day, "open_exposures": open_exposures, "overdue": overdue,
            "exploited_open": exploited_open, "risk": risk}


def running(deployment_id, team_id, criticality, last_scan_day, *versions) -> dict:
    """A deployment record of fleet G that runs wren libz at `versions` (none or one)."""
    return {"deployment_id": deployment_id, "team_id": team_id, "criticality": criticality,
            "windows": list(EVERY_DAY),
            "packages": [{"ecosystem": "wren", "package": "libz", "version": v}
                         for v in versions],
            "last_scan_day": last_scan_day}


class Case(s3.Case):
    """A test case that starts from fleet G, freshly reset."""

    def libz(self, *versions, day=0):
        self.released(*[("libz", version) for version in (versions or ("1.0.0", "1.1.0",
                                                                         "1.2.0"))], day=day)

    def advisory(self, advisory_id="A1") -> dict:
        got = self.status(get(f"/advisories/{advisory_id}", OPS), 200,
                          f"GET /advisories/{advisory_id}")
        return got.json["advisory"]

    def listed(self, token=OPS, **params) -> list:
        """The rows of GET /exposures with the query `params`, has_more false."""
        got = self.status(query("/exposures", token, **params), 200, f"GET /exposures {params}")
        self.assertIs(got.json.get("has_more"), False, f"GET /exposures {params} -> {got!r}")
        return got.json["exposures"]

    def totals(self, **params) -> dict:
        return self.status(query("/summary", OPS, **params), 200, f"GET /summary {params}").json

    def runs_at(self, deployment_id="d1", token=OPS, **params) -> dict:
        got = self.status(query(f"/deployments/{deployment_id}", token, **params), 200,
                          f"GET /deployments/{deployment_id} {params}")
        return got.json["deployment"]

    def day_is(self, day, why=""):
        """The highest accepted day, read off the summary."""
        self.assertEqual(self.totals()["day"], day, f"the highest accepted day; {why}")

    def timeline_v(self, keys=None):
        """Timeline V of RULES.md; `keys` may give Idempotency-Keys by name: amend, late,
        flag, accept. Returns the answers of those four requests by the same names."""
        keys = keys or {}
        self.libz()                                                             # 1  day 0
        self.runs("d1", 1, ("libz", "1.0.0"))                                   # 2  day 1
        self.ok(a1(), 201, "V3: A1 on day 3")                                   # 3  day 3
        self.runs("d1", 10, ("libz", "1.1.0"))                                  # 4  day 10
        out = {}
        out["amend"] = self.ok(amend("A1", 12, severity=95, key=keys.get("amend", AUTO)), 200,
                               "V5: amendment on day 12, severity 95")          # 5  day 12
        out["late"] = self.ok(scan("d1", 6, [("wren", "libz", "1.2.0")],
                                   key=keys.get("late", AUTO)), 200,
                              "V6: the late scan of d1 for day 6")              # 6  day 6
        self.runs("d2", 13, ("libz", "1.0.0"))                                  # 7  day 13
        out["flag"] = self.ok(flag_since("A1", 15, 9, key=keys.get("flag", AUTO)), 200,
                              "V8: flag on day 15, since 9")                    # 8  day 15
        out["accept"] = self.ok(accept("d2", "A1", 18, 16, token=T2,
                                       key=keys.get("accept", AUTO)), 201,
                                "V9: acceptance of (d2,A1) until 18 on day 16")  # 9 day 16
        return out
