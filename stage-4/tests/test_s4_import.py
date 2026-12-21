"""Stage 4 group 3, "Upgrades": the import of a stage-3 export.

fixtures/stage3-export.json was made by the stage-3 service itself: a short quarter up to day 8,
its export, every answer it gave on the way and what its reads showed at the end.
"""
import copy
import json
import os
import unittest

from helpers import Running, code
from test_s2_group2 import FEED, OPS, SCAN

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "stage3-export.json"), encoding="utf-8") as f:
    STAGE_3 = json.load(f)
with open(os.path.join(HERE, "fixtures", "stage2-export.json"), encoding="utf-8") as f:
    STAGE_2 = json.load(f)


class Stage3Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)
        self.assertEqual(self.s.call("POST", "/_test/import", body=STAGE_3["export"])[0], 204)

    def get(self, path):
        return self.s.call("GET", path, token=OPS)

    def scan(self, dep, day, version):
        return self.s.post("/deployments/%s/scans" % dep, {"day": day, "packages": [
            {"ecosystem": "plain", "package": "libz", "version": version}]}, token=SCAN)

    def tick(self, day):
        r = self.s.post("/releases", {"package": "tick", "version": "%d.0.0" % day, "day": day}, token=FEED)
        self.assertEqual(r[0], 201, r)

    def as_stage_3(self, path):
        """The read with stage 4's fields taken out, checked: nothing was accepted, amended or withdrawn."""
        status, body = self.get(path)
        self.assertEqual(status, 200, body)
        for e in body.get("exposures", ()):
            self.assertIsNone(e.pop("accepted_until"))
        if "advisory" in body:
            self.assertIsNone(body["advisory"].pop("amended_day"))
            self.assertIsNone(body["advisory"].pop("withdrawn_day"))
        return body

    def test_completed_responses_are_repeated_exactly(self):
        self.assertEqual(STAGE_3["export"]["format"], "exposure-export/3")
        for round_ in range(2):
            for r in STAGE_3["replies"]:
                got = self.s.post(r["path"], r["body"], token=r["token"], key=r["key"])
                self.assertEqual(got, (r["status"], r["response"]), r["key"])
            self.s.restart()

    def test_the_reads_show_what_stage_3_showed(self):
        for path, want in STAGE_3["reads"].items():
            self.assertEqual(self.as_stage_3(path), want, path)
        self.s.restart()
        for path, want in STAGE_3["reads"].items():
            self.assertEqual(self.as_stage_3(path), want, path)

    def test_the_quarter_continues(self):
        r = self.s.post("/releases", {"package": "libz", "version": "1.3.0", "day": 7}, token=FEED)
        self.assertEqual(code(r), "stale_time")
        self.assertEqual(code(self.s.post("/plans", {"day": 5, "slots": 1}, token=OPS)), "stale_time")
        r = self.s.post("/advisories/A1/amendments", {"day": 9, "severity": 95}, token=FEED)
        self.assertEqual((r[0], r[1]["advisory"]["amended_day"]), (200, 9))
        r = self.s.post("/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 12, "day": 9}, token=OPS)
        self.assertEqual(r[0], 201, r)
        got = self.get("/exposures?deployment_id=d1")[1]["exposures"][0]
        self.assertEqual((got["opened_day"], got["fix_by"], got["accepted_until"], got["overdue"]), (2, 9, 12, False))
        self.assertEqual(self.as_stage_3("/exposures?as_of=7"), STAGE_3["reads"]["/exposures?as_of=7"])   # the past stays
        r = self.s.post("/advisories/A1/withdrawal", {"day": 10}, token=FEED)
        self.assertEqual(r[0], 200)
        self.assertEqual(self.get("/exposures")[1]["exposures"], [])

    def test_a_scan_before_the_documents_highest_day_is_stale(self):
        r = self.scan("d1", 7, "1.2.0")
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        self.assertEqual(self.scan("d1", 8, "1.0.0")[0], 200)
        self.tick(20)
        r = self.scan("d1", 7, "1.2.0")      # 13 days back, but before the document's day 8
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        self.assertEqual(self.scan("d1", 9, "1.2.0")[0], 200)    # a late scan from the document's day on is taken
        self.assertEqual(self.get("/exposures?deployment_id=d1&as_of=10")[1]["exposures"], [])
        self.assertEqual(len(self.get("/exposures?deployment_id=d1&as_of=10&known=19")[1]["exposures"]), 1)

    def test_known_starts_at_the_documents_highest_day(self):
        for path in ("/exposures", "/summary"):
            for known in (4, 7):
                r = self.get(path + "?as_of=4&known=%d" % known)
                self.assertEqual((r[0], code(r)), (422, "validation_failed"), (path, known))
            self.assertEqual(self.get(path + "?as_of=4&known=8"), self.get(path + "?as_of=4"))
        self.tick(20)
        self.assertEqual(self.get("/summary?as_of=4&known=7")[0], 422)
        self.assertEqual(self.get("/summary?as_of=4&known=8"), self.get("/summary?as_of=4"))
        self.assertEqual(self.get("/exposures?as_of=9&known=9")[0], 200)

    def test_the_floors_travel_with_this_services_export(self):
        out = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(out["format"], "exposure-export/4")
        self.assertEqual(self.s.reset()[0], 204)
        self.assertEqual(self.s.call("POST", "/_test/import", body=out)[0], 204)
        self.s.restart()
        self.assertEqual(code(self.scan("d1", 7, "1.2.0")), "stale_time")
        self.assertEqual(self.get("/summary?as_of=4&known=7")[0], 422)
        self.assertEqual(self.as_stage_3("/exposures?as_of=4"), STAGE_3["reads"]["/exposures?as_of=4"])

    def test_only_what_a_service_exported(self):
        before = self.s.call("GET", "/_test/export")
        own = before[1]
        bad = []
        doc = copy.deepcopy(STAGE_3["export"])
        doc["format"] = "exposure-export/4"     # a stage-3 state under this service's name
        bad.append(doc)
        doc = copy.deepcopy(own)
        doc["format"] = "exposure-export/3"     # this service's state under the stage-3 name
        bad.append(doc)
        doc = copy.deepcopy(STAGE_3["export"])
        doc["state"]["day"] = 9                 # the checksum no longer fits
        bad.append(doc)
        for doc in bad:
            r = self.s.call("POST", "/_test/import", body=doc)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"))
            self.assertEqual(self.s.call("GET", "/_test/export"), before)

    def test_an_older_document_has_the_same_floors(self):
        self.assertEqual(self.s.call("POST", "/_test/import", body=STAGE_2["export"])[0], 204)   # its highest day is 4
        self.tick(10)
        r = self.s.post("/deployments/d1/scans", {"day": 3, "packages": []}, token=SCAN)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        self.assertEqual(self.s.post("/deployments/d1/scans", {"day": 4, "packages": []}, token=SCAN)[0], 200)
        self.assertEqual(self.get("/summary?as_of=4&known=4")[0], 200)
        self.assertEqual(self.get("/summary?as_of=3&known=4")[0], 422)


if __name__ == "__main__":
    unittest.main()
