"""Group 3: exposures, their listing, the summary, plans, export and import."""
import json
import os
import unittest

from helpers import Running, code

FEED, SCAN, OPS, T1, T2 = "tok-feed", "tok-scan", "tok-ops", "tok-t1", "tok-t2"


class Group3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = os.environ.get("PLAN_POLICY")
        os.environ["PLAN_POLICY"] = "baseline"  # the plans below are the exact answers of §14
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        if cls.policy is None:
            os.environ.pop("PLAN_POLICY", None)
        else:
            os.environ["PLAN_POLICY"] = cls.policy

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def release(self, package, *versions, day=0):
        for v in versions:
            self.assertEqual(self.s.post("/releases", {"package": package, "version": v, "day": day}, token=FEED)[0], 201)

    def advisory(self, adv_id, package, ranges, severity, day, likelihood=100):
        rs = [{"introduced": a, "fixed": b} for a, b in ranges]
        r = self.s.post("/advisories", {"advisory_id": adv_id, "package": package, "ranges": rs,
                                        "severity": severity, "likelihood": likelihood, "day": day}, token=FEED)
        self.assertEqual(r[0], 201)

    def scan(self, dep, day, **packages):
        body = {"day": day, "packages": [{"package": p, "version": v} for p, v in packages.items()]}
        r = self.s.post("/deployments/%s/scans" % dep, body, token=SCAN)
        self.assertEqual(r[0], 200, r)

    def exposures(self, token=OPS, query=""):
        r = self.s.call("GET", "/exposures" + query, token=token)
        self.assertEqual(r[0], 200, r)
        return r[1]

    def test_open_through_scan_and_publication_close_and_reopen(self):
        self.release("libz", "1.0.0", "1.1.0", "1.2.0")
        self.advisory("A1", "libz", [("1.0.0", "1.2.0")], 75, day=3)
        self.assertEqual(self.exposures()["exposures"], [])
        self.scan("d1", 4, libz="1.0.0")  # opens through the scan, on the scan's day
        self.assertEqual(self.exposures(), {"exposures": [
            {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "plain", "package": "libz", "version": "1.0.0",
             "via": ["libz"], "opened_day": 4, "fix_by": 34, "exploited": False, "overdue": False,
             "accepted_until": None}], "has_more": False})   # stage 4: every exposure record carries it
        self.scan("d1", 6, libz="1.1.0")  # still inside the range: the same exposure, new version
        e = self.exposures()["exposures"][0]
        self.assertEqual((e["version"], e["opened_day"], e["fix_by"]), ("1.1.0", 4, 34))
        self.scan("d1", 8, libz="1.2.0")  # fixed is outside: closes
        self.assertEqual(self.exposures()["exposures"], [])
        self.scan("d1", 9, libz="1.0.0")  # holds again: a new exposure with its own days
        e = self.exposures()["exposures"][0]
        self.assertEqual((e["opened_day"], e["fix_by"]), (9, 39))
        self.scan("d1", 10)  # runs nothing: closes
        self.assertEqual(self.exposures()["exposures"], [])
        self.scan("d2", 11, libz="1.1.0")
        self.advisory("A2", "libz", [(None, "1.0.0"), ("1.1.0", None)], 95, day=12)  # opens through publication
        e = self.exposures()["exposures"]
        self.assertEqual([(x["deployment_id"], x["advisory_id"], x["opened_day"], x["fix_by"]) for x in e],
                         [("d2", "A1", 11, 41), ("d2", "A2", 12, 19)])

    def test_fix_by_bands_exploited_overdue(self):
        self.release("p", "1.0.0")
        for adv_id, sev in (("S100", 100), ("S90", 90), ("S89", 89), ("S70", 70), ("S69", 69), ("S40", 40), ("S39", 39), ("S00", 0)):
            self.advisory(adv_id, "p", [(None, None)], sev, day=0)
        self.scan("d1", 2, p="1.0.0")
        got = {x["advisory_id"]: x["fix_by"] for x in self.exposures()["exposures"]}
        self.assertEqual(got, {"S100": 9, "S90": 9, "S89": 32, "S70": 32, "S69": 92, "S40": 92, "S39": 182, "S00": 182})
        self.s.post("/advisories/S90/exploited", {"day": 9}, token=FEED)  # highest day 9 = fix_by: not overdue
        got = {x["advisory_id"]: (x["exploited"], x["overdue"]) for x in self.exposures()["exposures"]}
        self.assertEqual(got["S90"], (True, False))
        self.assertEqual(got["S100"], (False, False))
        self.s.post("/deployments/d1/changes", {"day": 10, "criticality": 5}, token=OPS)  # day 10 > 9: overdue
        got = {x["advisory_id"]: (x["overdue"], x["fix_by"]) for x in self.exposures()["exposures"]}
        self.assertEqual((got["S90"], got["S100"], got["S89"]), ((True, 9), (True, 9), (False, 32)))
        # summary on day 10 with criticality 5: S100 500*5, S90 450*10*5, the rest 5*sev
        want = 5 * 100 * 5 + 5 * 90 * 10 * 5 + 5 * (89 + 70 + 69 + 40 + 39 + 0)
        self.assertEqual(self.s.call("GET", "/summary", token=OPS),
                         (200, {"day": 10, "open_exposures": 8, "overdue": 2, "exploited_open": 1, "risk": want}))
        self.assertEqual(self.s.call("GET", "/summary", token=T1)[0], 403)

    def test_listing_order_paging_filters(self):
        self.release("p", "1.0.0")
        for adv_id in ("b", "B", "a10", "a9"):
            self.advisory(adv_id, "p", [(None, None)], 50, day=0)
        self.scan("d2", 1, p="1.0.0")
        self.scan("d1", 1, p="1.0.0")
        order = [(x["deployment_id"], x["advisory_id"]) for x in self.exposures()["exposures"]]
        self.assertEqual(order, [(d, a) for d in ("d1", "d2") for a in ("B", "a10", "a9", "b")])
        page = self.exposures(query="?limit=3")
        self.assertEqual(([x["advisory_id"] for x in page["exposures"]], page["has_more"]), (["B", "a10", "a9"], True))
        page = self.exposures(query="?limit=3&after=d1/a9")
        self.assertEqual(([(x["deployment_id"], x["advisory_id"]) for x in page["exposures"]], page["has_more"]),
                         ([("d1", "b"), ("d2", "B"), ("d2", "a10")], True))
        page = self.exposures(query="?limit=500&after=d2/a10")
        self.assertEqual(([x["advisory_id"] for x in page["exposures"]], page["has_more"]), (["a9", "b"], False))
        self.assertEqual(self.exposures(query="?limit=8")["has_more"], False)
        self.assertEqual(self.exposures(query="?after=zz/zz")["exposures"], [])
        self.assertEqual({x["deployment_id"] for x in self.exposures(token=T1)["exposures"]}, {"d1"})
        self.assertEqual({x["deployment_id"] for x in self.exposures(query="?deployment_id=d2")["exposures"]}, {"d2"})
        self.assertEqual(len(self.exposures(token=T2, query="?deployment_id=d2")["exposures"]), 4)
        for q, tok in (("?deployment_id=d2", T1), ("?deployment_id=nope", OPS), ("?deployment_id=nope", T1)):
            r = self.s.call("GET", "/exposures" + q, token=tok)
            self.assertEqual((r[0], code(r)), (404, "not_found"), q)
        for q in ("?limit=0", "?limit=501", "?limit=abc", "?limit=-1", "?limit=1.5", "?limit=", "?after=d1", "?after=d1/a/b",
                  "?after=/a", "?after=d1/", "?after=d%201/a"):
            r = self.s.call("GET", "/exposures" + q, token=OPS)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), q)
        self.assertEqual(self.s.call("GET", "/exposures", token=FEED)[0], 403)
        self.assertEqual(self.s.call("GET", "/exposures")[0], 401)

    def test_plan_starting_policy(self):
        self.release("libz", "1.0.0", "1.1.0", "1.2.0", "1.3.0")
        self.release("app", "2.0.0", "2.1.0")
        self.advisory("A1", "libz", [("1.0.0", "1.2.0")], 75, day=0)
        self.advisory("A2", "app", [(None, "2.1.0")], 80, day=0)
        self.advisory("A3", "libz", [(None, None)], 99, day=0)  # no version closes it
        self.scan("d1", 0, libz="1.0.0", app="2.0.0")   # criticality 3, windows 0 and 3
        self.scan("d2", 0, libz="1.1.0")                 # criticality 5, window 1
        r = self.s.post("/plans", {"day": 7, "slots": 12}, token=OPS)  # day 7: 7 mod 7 = 0, only d1
        self.assertEqual(r, (201, {"plan": {"day": 7, "slots": 12, "upgrades": [
            {"deployment_id": "d1", "ecosystem": "plain", "package": "app", "version": "2.1.0"},     # weight 240
            {"deployment_id": "d1", "ecosystem": "plain", "package": "libz", "version": "1.2.0"}]}}))  # weight 225, oldest fix
        r = self.s.post("/plans", {"day": 7, "slots": 1}, token=OPS)
        self.assertEqual((r[0], code(r)), (409, "already_planned"))
        # a plan changes nothing a deployment runs
        d = self.s.call("GET", "/deployments/d1", token=OPS)[1]["deployment"]
        self.assertEqual(d["packages"], [{"ecosystem": "plain", "package": "app", "version": "2.0.0"}, {"ecosystem": "plain", "package": "libz", "version": "1.0.0"}])
        r = self.s.post("/plans", {"day": 8, "slots": 0}, token=OPS)  # day 8: d2's window, no slots
        self.assertEqual(r[1]["plan"]["upgrades"], [])
        r = self.s.post("/plans", {"day": 10, "slots": 1}, token=OPS)  # day 10: 3, d1, one slot: the heavier
        self.assertEqual(r[1]["plan"]["upgrades"], [{"deployment_id": "d1", "ecosystem": "plain", "package": "app", "version": "2.1.0"}])
        r = self.s.post("/plans", {"day": 11, "slots": 5}, token=OPS)  # no window on 4
        self.assertEqual(r[1]["plan"]["upgrades"], [])
        for body in ({"day": 12}, {"slots": 1}, {"day": 12, "slots": -1}, {"day": 12, "slots": 1001},
                     {"day": 12, "slots": "1"}, {"day": 12, "slots": 1, "x": 1}):
            r = self.s.post("/plans", body, token=OPS)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), body)
        self.assertEqual(self.s.post("/plans", {"day": 12, "slots": 1}, token=T1)[0], 403)
        self.assertEqual(self.s.post("/plans", {"day": 12, "slots": 1000}, token=OPS)[0], 201)

    def test_export_import(self):
        self.release("libz", "1.0.0", "1.2.0")
        self.advisory("A1", "libz", [("1.0.0", "1.2.0")], 95, day=1)
        self.scan("d1", 2, libz="1.0.0")
        self.s.post("/tokens", {"team_id": "t1", "token": "t1-new", "day": 3}, token=OPS)
        self.s.post("/deployments/d1/changes", {"day": 4, "criticality": 5}, token=OPS)
        plan = self.s.post("/plans", {"day": 7, "slots": 3}, token=OPS, key="P7")
        seen = lambda: (self.exposures(), self.s.call("GET", "/summary", token=OPS),
                        self.s.call("GET", "/deployments/d1", token="t1-new"), self.s.call("GET", "/advisories/A1", token=OPS))
        before = seen()
        status, doc = self.s.call("GET", "/_test/export")
        self.assertEqual(status, 200)
        # a document the service did not produce: 422, nothing changes
        for bad in ({}, {"teams": []}, [], dict(doc, checksum="0" * 64), dict(doc, extra=1),
                    dict(doc, state=dict(doc["state"], day=99))):
            r = self.s.call("POST", "/_test/import", body=bad)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"))
        self.assertEqual(self.s.call("POST", "/_test/import", raw=b"{")[0], 422)
        self.assertEqual(seen(), before)
        self.s.reset()
        self.assertEqual(self.exposures()["exposures"], [])
        self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204)
        self.assertEqual(seen(), before)
        self.assertEqual(self.s.call("GET", "/_test/export")[1], doc)
        # it behaves as the exporter would: keys, tokens, day, plans all there
        self.assertEqual(self.s.post("/plans", {"day": 7, "slots": 3}, token=OPS, key="P7"), plan)
        self.assertEqual(code(self.s.post("/plans", {"day": 7, "slots": 9}, token=OPS)), "already_planned")
        self.assertEqual(code(self.s.post("/plans", {"day": 6, "slots": 9}, token=OPS)), "stale_time")
        self.assertEqual(code(self.s.post("/tokens", {"role": "feed", "token": "tok-t1", "day": 7}, token=OPS)), "token_taken")
        self.assertEqual(self.s.call("GET", "/deployments/d1", token="tok-t1")[0], 401)
        self.scan("d1", 8, libz="1.2.0")
        self.assertEqual(self.exposures()["exposures"], [])
        self.s.restart()  # the imported state is on disk
        self.assertEqual(self.s.post("/plans", {"day": 7, "slots": 3}, token=OPS, key="P7"), plan)
        self.assertEqual(self.s.call("GET", "/summary", token=OPS)[1]["open_exposures"], 0)

    def test_restart_keeps_exposures_and_plans(self):
        self.release("libz", "1.0.0", "1.2.0")
        self.advisory("A1", "libz", [("1.0.0", "1.2.0")], 95, day=1)
        self.scan("d1", 2, libz="1.0.0")
        self.s.post("/plans", {"day": 3, "slots": 3}, token=OPS)
        before = (self.exposures(), self.s.call("GET", "/summary", token=OPS))
        self.s.restart()
        self.assertEqual((self.exposures(), self.s.call("GET", "/summary", token=OPS)), before)
        self.assertEqual(code(self.s.post("/plans", {"day": 3, "slots": 3}, token=OPS)), "already_planned")


if __name__ == "__main__":
    unittest.main()
