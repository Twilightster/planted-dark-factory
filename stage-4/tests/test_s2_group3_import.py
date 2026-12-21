"""Stage 2 "Upgrades": the import takes a document exported by the stage-1 service.

fixtures/stage1-export.json was made by the stage-1 service itself: a short quarter, its export,
and every answer the stage-1 service gave on the way.
"""
import copy
import json
import os
import unittest

from helpers import Running, code

OPS, FEED, SCAN = "tok-ops", "tok-feed", "tok-scan"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "stage1-export.json"), encoding="utf-8") as f:
    FIXTURE = json.load(f)


class Stage1Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def load(self):
        self.assertEqual(FIXTURE["export"]["format"], "exposure-export/1")
        self.assertEqual(self.s.call("POST", "/_test/import", body=FIXTURE["export"])[0], 204)

    def test_completed_responses_are_repeated_exactly(self):
        self.load()
        for round_ in range(2):
            for r in FIXTURE["replies"]:
                got = self.s.post(r["path"], r["body"], token=r["token"], key=r["key"])
                self.assertEqual(got, (r["status"], r["response"]), r["key"])   # as stage 1 said it: no `ecosystem`
            self.s.restart()
        plan = [r for r in FIXTURE["replies"] if r["path"] == "/plans"][0]
        self.assertEqual(plan["response"]["plan"]["upgrades"], [{"deployment_id": "d2", "package": "liba", "version": "1.1.0"}])

    def test_every_package_is_plain_and_the_quarter_continues(self):
        self.load()
        r = self.s.call("GET", "/deployments/d1", token=OPS)
        self.assertEqual(r[1]["deployment"]["packages"], [{"ecosystem": "plain", "package": "liba", "version": "1.0.0"}])
        r = self.s.call("GET", "/exposures", token=OPS)
        self.assertEqual([(e["deployment_id"], e["ecosystem"], e["package"], e["exploited"]) for e in r[1]["exposures"]],
                         [("d1", "plain", "liba", True), ("d2", "plain", "liba", True)])
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=OPS)[1]["advisory"]["ecosystem"], "plain")
        self.assertEqual(self.s.call("GET", "/summary", token=OPS)[1]["day"], 2)
        r = self.s.post("/releases", {"ecosystem": "plain", "package": "liba", "version": "1.1.0", "day": 2}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_released"))
        r = self.s.post("/releases", {"package": "liba", "version": "1.2.0", "day": 1}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        r = self.s.post("/plans", {"day": 2, "slots": 5}, token=OPS)
        self.assertEqual((r[0], code(r)), (409, "already_planned"))
        r = self.s.post("/plans", {"day": 3, "slots": 5}, token=OPS)
        self.assertEqual(r[0], 201, r)
        self.assertEqual(sorted(u["deployment_id"] for u in r[1]["plan"]["upgrades"]), ["d1", "d2"])
        self.assertEqual({(u["ecosystem"], u["package"], u["version"]) for u in r[1]["plan"]["upgrades"]}, {("plain", "liba", "1.1.0")})
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "liba", "version": "1.1", "day": 3}, token=FEED)
        self.assertEqual(r[0], 201)                                   # stage 2 goes on: another ecosystem, same name
        out = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(out["format"], "exposure-export/4")
        before = self.s.call("GET", "/exposures", token=OPS)
        self.assertEqual(self.s.reset()[0], 204)
        self.assertEqual(self.s.call("POST", "/_test/import", body=out)[0], 204)
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS), before)

    def test_a_foreign_document_is_422_and_changes_nothing(self):
        self.load()
        before = self.s.call("GET", "/_test/export")
        bad = []
        doc = copy.deepcopy(FIXTURE["export"])
        doc["state"]["day"] = 9                                       # the checksum no longer fits
        bad.append(doc)
        doc = copy.deepcopy(FIXTURE["export"])
        doc["format"] = "exposure-export/3"                           # a stage-1 state under this service's name
        bad.append(doc)
        doc = copy.deepcopy(FIXTURE["export"])
        doc["format"] = "exposure-export/2"                           # a stage-1 state under the stage-2 name
        bad.append(doc)
        bad.extend([{}, [], "x", {"format": "exposure-export/1"}, FIXTURE["export"]["state"]])
        for doc in bad:
            r = self.s.call("POST", "/_test/import", body=doc)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"))
            self.assertEqual(self.s.call("GET", "/_test/export"), before)


if __name__ == "__main__":
    unittest.main()
