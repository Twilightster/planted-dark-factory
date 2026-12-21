"""Stage 3 group 3: `as_of` on the three reads ("Reading the past") and the import of a stage-2 export ("Upgrades").

fixtures/stage2-export.json was made by the stage-2 service itself: a short quarter, its export,
every answer it gave on the way and what its reads showed at the end.
"""
import json
import os
import threading
import time
import unittest

from helpers import Running, code
from test_s2_group2 import FEED, OPS, SCAN, T2
from test_s3_group1 import Posting, req

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "fixtures", "stage2-export.json"), encoding="utf-8") as f:
    STAGE_2 = json.load(f)
with open(os.path.join(HERE, "fixtures", "stage1-export.json"), encoding="utf-8") as f:
    STAGE_1 = json.load(f)

READS = ("/exposures", "/summary", "/deployments/d1", "/deployments/d3", "/deployments/d4")


def at(path, day):
    return "%s%sas_of=%s" % (path, "&" if "?" in path else "?", day)


class Past(Posting):
    def get(self, path, token=OPS):
        return self.s.call("GET", path, token=token)

    def rows(self, path, token=OPS):
        status, body = self.get(path, token)
        self.assertEqual(status, 200, body)
        return [(e["deployment_id"], e["advisory_id"], e["version"], e["via"], e["exploited"], e["overdue"])
                for e in body["exposures"]]

    def story(self):
        """Seven days: d1 (criticality 5, 1 from day 3) and d4 (criticality 2) behind wren libz 1.1.0."""
        for package, version, needs in (("libz", "1.0.0", []), ("libz", "1.1.0", []),
                                        ("api", "1.0.0", [req("libz")]), ("worker", "1.0.0", [req("libz")])):
            self.assertEqual(self.post(package, version, needs)[0], 201)
        self.advisory("A1", "wren", "libz", [(None, "1.1.0")], severity=50)
        self.scan("d1", 1, ("wren", "libz", "1.0.0"), ("wren", "api", "1.0.0"))
        self.scan("d4", 2, ("wren", "libz", "1.0.0"))
        self.assertEqual(self.s.post("/deployments/d1/changes", {"day": 3, "criticality": 1}, token=OPS)[0], 200)
        self.assertEqual(self.s.post("/advisories/A1/exploited", {"day": 3}, token=FEED)[0], 200)
        self.scan("d1", 4, ("wren", "libz", "1.0.0"), ("wren", "api", "1.0.0"), ("wren", "worker", "1.0.0"))
        self.scan("d4", 5, ("wren", "libz", "1.1.0"))
        self.scan("d3", 6, ("wren", "libz", "1.0.0"))   # opens and closes on day 6
        self.scan("d3", 6, ("wren", "libz", "1.1.0"))
        self.assertEqual(self.post("libz", "1.2.0", day=7)[0], 201)

    def test_the_exposures_open_at_the_end_of_each_day(self):
        self.story()
        d1, d4 = ("d1", "A1", "1.0.0"), ("d4", "A1", "1.0.0")
        self.assertEqual(self.rows(at("/exposures", 0)), [])
        self.assertEqual(self.rows(at("/exposures", 1)), [d1 + (["api"], False, False)])
        self.assertEqual(self.rows(at("/exposures", 2)), [d1 + (["api"], False, False), d4 + (["libz"], False, False)])
        self.assertEqual(self.rows(at("/exposures", 3)), [d1 + (["api"], True, False), d4 + (["libz"], True, False)])
        self.assertEqual(self.rows(at("/exposures", 4)), [d1 + (["api", "worker"], True, False), d4 + (["libz"], True, False)])
        for day in (5, 6):   # d4 closed on day 5; d3 was never open at the end of a day
            self.assertEqual(self.rows(at("/exposures", day)), [d1 + (["api", "worker"], True, False)])
        self.assertEqual(self.get(at("/exposures", 7)), self.get("/exposures"))
        row = self.get(at("/exposures", 1))[1]["exposures"][0]
        now = self.get("/exposures")[1]["exposures"][0]
        self.assertEqual(sorted(row), sorted(now))
        self.assertEqual((row["opened_day"], row["fix_by"], row["ecosystem"], row["package"]),
                         (1, now["fix_by"], "wren", "libz"))

    def test_the_summary_of_a_day_uses_that_days_weights(self):
        self.story()
        want = {0: (0, 0, 0), 1: (1, 0, 250), 2: (2, 0, 350), 3: (2, 2, 1500), 4: (2, 2, 1500), 5: (1, 1, 500), 6: (1, 1, 500)}
        for day, (count, exploited, risk) in want.items():
            self.assertEqual(self.get(at("/summary", day)), (200, {
                "day": day, "open_exposures": count, "overdue": 0, "exploited_open": exploited, "risk": risk}), day)
        self.assertEqual(self.get(at("/summary", 7)), self.get("/summary"))

    def test_overdue_is_as_of_past_fix_by(self):
        self.story()
        due = self.get("/exposures")[1]["exposures"][0]["fix_by"]
        self.assertEqual(self.post("libz", "1.3.0", day=due + 2)[0], 201)
        self.assertEqual([r[5] for r in self.rows(at("/exposures", due))], [False])
        self.assertEqual([r[5] for r in self.rows(at("/exposures", due + 1))], [True])
        self.assertEqual(self.get(at("/summary", due))[1]["overdue"], 0)
        self.assertEqual(self.get(at("/summary", due + 1))[1], {
            "day": due + 1, "open_exposures": 1, "overdue": 1, "exploited_open": 1, "risk": 1 * 50 * 10 * 5})

    def test_the_deployment_as_it_stood(self):
        self.story()

        def dep(dep_id, day):
            d = self.get(at("/deployments/" + dep_id, day))[1]["deployment"]
            return d["criticality"], [(p["package"], p["version"]) for p in d["packages"]], d["last_scan_day"]

        self.assertEqual(dep("d1", 0), (5, [], None))
        self.assertEqual(dep("d1", 2), (5, [("api", "1.0.0"), ("libz", "1.0.0")], 1))
        self.assertEqual(dep("d1", 3), (1, [("api", "1.0.0"), ("libz", "1.0.0")], 1))
        self.assertEqual(dep("d1", 4), (1, [("api", "1.0.0"), ("libz", "1.0.0"), ("worker", "1.0.0")], 4))
        self.assertEqual(dep("d4", 4), (2, [("libz", "1.0.0")], 2))
        self.assertEqual(dep("d4", 5), (2, [("libz", "1.1.0")], 5))
        self.assertEqual(dep("d3", 5), (3, [], None))
        self.assertEqual(dep("d3", 6), (3, [("libz", "1.1.0")], 6))
        self.assertEqual(self.get(at("/deployments/d1", 7)), self.get("/deployments/d1"))
        self.assertEqual(sorted(self.get(at("/deployments/d1", 2))[1]["deployment"]),
                         sorted(self.get("/deployments/d1")[1]["deployment"]))

    def test_a_day_that_is_not_one_is_422_after_limit_and_after(self):
        self.story()
        for path in ("/exposures", "/summary", "/deployments/d1"):
            for bad in ("8", "-1", "x", "1.0", "", "1e0", "%201", "1&as_of=1"):
                r = self.get(at(path, bad))
                self.assertEqual((r[0], code(r)), (422, "validation_failed"), (path, bad))
            self.assertEqual(self.get(at(path, 0))[0], 200)
        for query, word in (("limit=0&as_of=99", "limit"), ("after=x&as_of=99", "after"), ("as_of=99&limit=0", "limit"),
                            ("as_of=99&ecosystem=nope", "as_of"), ("as_of=99&deployment_id=nope", "as_of")):
            r = self.get("/exposures?" + query)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), query)
            self.assertIn(word, r[1]["error"]["message"], query)
        r = self.get("/exposures?as_of=1&deployment_id=nope")          # a good day: as without as_of
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        r = self.get("/deployments/nope?as_of=99")                     # the id in the path comes first (§4)
        self.assertEqual((r[0], code(r)), (404, "not_found"))

    def test_the_other_parameters_apply_as_without_as_of(self):
        self.story()
        self.assertEqual([r[0] for r in self.rows("/exposures?as_of=2&deployment_id=d4")], ["d4"])
        self.assertEqual([r[0] for r in self.rows("/exposures?as_of=2", token=T2)], ["d4"])
        r = self.get("/exposures?as_of=2&deployment_id=d1", token=T2)
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        self.assertEqual(self.get("/deployments/d1?as_of=2", token=T2)[0], self.get("/deployments/d1", token=T2)[0])
        self.assertEqual(self.get("/deployments/d4?as_of=2", token=T2)[0], 200)
        self.assertEqual(self.rows("/exposures?as_of=2&ecosystem=heron"), [])
        self.assertEqual(len(self.rows("/exposures?as_of=2&ecosystem=wren")), 2)
        first = self.get("/exposures?as_of=2&limit=1")[1]
        self.assertEqual(([e["deployment_id"] for e in first["exposures"]], first["has_more"]), (["d1"], True))
        rest = self.get("/exposures?as_of=2&limit=1&after=d1/A1")[1]
        self.assertEqual(([e["deployment_id"] for e in rest["exposures"]], rest["has_more"]), (["d4"], False))
        self.assertEqual(self.get("/summary?as_of=2", token=T2)[0], self.get("/summary", token=T2)[0])

    def test_the_past_outlives_a_restart_and_an_export(self):
        self.story()
        paths = [at(path, day) for path in READS + ("/exposures?limit=1",) for day in range(8)]
        before = [self.get(path) for path in paths]
        self.s.restart()
        self.assertEqual([self.get(path) for path in paths], before)
        out = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(self.s.reset()[0], 204)
        self.assertEqual(self.get("/summary?as_of=1")[0], 422)
        self.assertEqual(self.s.call("POST", "/_test/import", body=out)[0], 204)
        self.assertEqual([self.get(path) for path in paths], before)
        self.s.restart()
        self.assertEqual([self.get(path) for path in paths], before)

    def test_fifty_reads_of_the_past_in_flight(self):
        self.story()
        paths = [at(path, n % 8) for n, path in enumerate(READS * 10)]
        got = [None] * len(paths)

        def read(n):
            got[n] = self.get(paths[n])[0]

        threads = [threading.Thread(target=read, args=(n,)) for n in range(len(paths))]
        began = time.monotonic()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(got, [200] * 50)
        self.assertLess(time.monotonic() - began, 1.0)


class Stage2Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def load(self, fixture=STAGE_2):
        self.assertEqual(self.s.call("POST", "/_test/import", body=fixture["export"])[0], 204)

    def get(self, path):
        return self.s.call("GET", path, token=OPS)

    def as_stage_2(self, path):
        """The read with `via` and stage 4's `accepted_until` taken out, checked: nothing requires anything, nothing is accepted."""
        status, body = self.get(path)
        self.assertEqual(status, 200, body)
        for e in body.get("exposures", ()):
            self.assertEqual(e.pop("via"), [e["package"]])
            self.assertIsNone(e.pop("accepted_until"))
        return body

    def test_completed_responses_are_repeated_exactly(self):
        self.assertEqual(STAGE_2["export"]["format"], "exposure-export/2")
        self.load()
        for round_ in range(2):
            for r in STAGE_2["replies"]:
                got = self.s.post(r["path"], r["body"], token=r["token"], key=r["key"])
                self.assertEqual(got, (r["status"], r["response"]), r["key"])   # as stage 2 said it: no `requires`, no `via`
            self.s.restart()
        self.assertNotIn("requires", [r for r in STAGE_2["replies"] if r["key"] == "r1"][0]["response"]["release"])

    def test_every_package_keeps_its_ecosystem_and_requires_nothing(self):
        self.load()
        for path, want in STAGE_2["reads"].items():
            self.assertEqual(self.as_stage_2(path), want, path)
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "libz", "version": "2.1.0", "day": 4}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_released"))
        r = self.s.post("/yanks", {"ecosystem": "heron", "package": "libz", "version": "2", "day": 4}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_yanked"))

    def test_the_quarter_continues(self):
        self.load()
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "libz", "version": "3.0", "day": 3}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        r = self.s.post("/plans", {"day": 4, "slots": 2}, token=OPS)
        self.assertEqual((r[0], code(r)), (409, "already_planned"))
        r = self.s.post("/plans", {"day": 5, "slots": 2}, token=OPS)   # d2 is frozen on days 4 and 5, libz 2.0 is yanked
        self.assertEqual(r[0], 201, r)
        self.assertEqual(r[1]["plan"]["upgrades"], [{"deployment_id": "d1", "ecosystem": "heron", "package": "libz", "version": "2.1"}])
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "app", "version": "1.0", "day": 5,
                                      "requires": [req("libz", "2.1")]}, token=FEED)
        self.assertEqual(r[0], 201, r)                                 # stage 3 goes on
        r = self.s.post("/deployments/d2/scans", {"day": 6, "packages": [
            {"ecosystem": "heron", "package": "libz", "version": "1.0.0"}, {"ecosystem": "heron", "package": "app", "version": "1.0"}]},
            token=SCAN)
        self.assertEqual(r[0], 200, r)
        self.assertEqual([e["via"] for e in self.get("/exposures?deployment_id=d2")[1]["exposures"]], [["app"]])

    def test_the_past_starts_at_the_documents_highest_day(self):
        self.load()
        paths = ("/exposures", "/summary", "/deployments/d1")
        for path in paths:
            for day in (0, 3):
                r = self.get(at(path, day))
                self.assertEqual((r[0], code(r)), (422, "validation_failed"), (path, day))
            self.assertEqual(self.get(at(path, 4)), self.get(path))
            self.assertEqual(self.get(at(path, 5))[0], 422)
        r = self.s.post("/deployments/d1/scans", {"day": 6, "packages": []}, token=SCAN)
        self.assertEqual(r[0], 200, r)
        self.assertEqual(self.get("/deployments/d1")[1]["deployment"]["packages"], [])
        for day in (4, 5):   # as the export left it
            for path in paths:
                want = dict(STAGE_2["reads"][path])
                if path == "/summary":
                    want["day"] = day
                self.assertEqual(self.as_stage_2(at(path, day)), want, (path, day))
        self.assertEqual(self.get("/summary?as_of=3")[0], 422)
        out = self.s.call("GET", "/_test/export")[1]                    # the floor travels with this service's export
        self.assertEqual(out["format"], "exposure-export/3")
        self.assertEqual(self.s.reset()[0], 204)
        self.assertEqual(self.s.call("POST", "/_test/import", body=out)[0], 204)
        self.s.restart()
        self.assertEqual(self.get("/summary?as_of=3")[0], 422)
        self.assertEqual(self.as_stage_2("/exposures?as_of=5"), STAGE_2["reads"]["/exposures"])

    def test_the_same_floor_after_a_stage_1_import(self):
        self.load(STAGE_1)
        self.assertEqual(self.get("/summary")[1]["day"], 2)
        for path in ("/exposures", "/summary", "/deployments/d1"):
            self.assertEqual(self.get(at(path, 1))[0], 422)
            self.assertEqual(self.get(at(path, 2)), self.get(path))


if __name__ == "__main__":
    unittest.main()
