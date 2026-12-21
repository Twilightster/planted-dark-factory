"""Group 2: versions, releases, advisories, scans, the deployment record, changes."""
import unittest

from helpers import Running, code

FEED, SCAN, OPS, T1, T2 = "tok-feed", "tok-scan", "tok-ops", "tok-t1", "tok-t2"
ADV = {"advisory_id": "A1", "package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
       "severity": 75, "likelihood": 120, "day": 3}


class Group2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def release(self, package, version, day=0):
        return self.s.post("/releases", {"package": package, "version": version, "day": day}, token=FEED)

    def is422(self, r, note=None):
        self.assertEqual((r[0], code(r)), (422, "validation_failed"), note)

    def test_release(self):
        self.assertEqual(self.release("libz", "1.2.0"),
                         (201, {"release": {"ecosystem": "plain", "package": "libz", "version": "1.2.0", "day": 0, "requires": []}}))
        r = self.release("libz", "1.2.0", day=1)
        self.assertEqual((r[0], code(r)), (409, "already_released"))
        self.assertEqual(self.release("libz", "1.10.0")[0], 201)
        self.assertEqual(self.s.post("/releases", {"package": "a", "version": "1.0.0", "day": 0}, token=OPS)[0], 403)

    def test_version_and_name_text(self):
        for v in ("1.2", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "1.2.3 ", " 1.2.3", "v1.2.3", "1.2.x", "1..3",
                  "1.2.3-rc1", "1234567890.0.0", "-1.0.0", "+1.0.0", "1.2.3\n", "", 1, None, "١.٢.٣"):
            self.is422(self.release("libz", v), v)
        for v in ("0.0.0", "999999999.999999999.999999999", "10.0.1"):
            self.assertEqual(self.release("libz", v)[0], 201, v)
        for name in ("Libz", "-libz", "lib_z", "", "a" * 65, "lib z", 7, "libz\n"):
            self.is422(self.release(name, "1.0.0"), name)
        for name in ("a", "0", "a" * 64, "9-lib-", "a--b"):
            self.assertEqual(self.release(name, "1.0.0")[0], 201, name)

    def test_advisory(self):
        r = self.s.post("/advisories", ADV, token=FEED)  # the package has no release yet
        want = dict(ADV, ecosystem="plain", published_day=3, exploited_day=None,
                    amended_day=None, withdrawn_day=None)   # stage 4: always on the record
        del want["day"]
        self.assertEqual(r, (201, {"advisory": want}))
        r = self.s.post("/advisories", dict(ADV, package="other", day=4), token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_exists"))
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=OPS), (200, {"advisory": want}))
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=FEED)[0], 403)
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=T1)[0], 403)
        self.assertEqual(self.s.call("GET", "/advisories/A1")[0], 401)
        r = self.s.call("GET", "/advisories/A9", token=OPS)
        self.assertEqual((r[0], code(r)), (404, "not_found"))

    def test_advisory_validation(self):
        rng = {"introduced": "1.0.0", "fixed": "1.2.0"}
        for change in (
            {"ranges": []}, {"ranges": [rng] * 11}, {"ranges": "x"},
            {"ranges": [{"introduced": "1.2.0", "fixed": "1.2.0"}]},
            {"ranges": [{"introduced": "1.10.0", "fixed": "1.9.0"}]},
            {"ranges": [{"introduced": "1.0.0"}]}, {"ranges": [{"fixed": "1.0.0"}]},
            {"ranges": [dict(rng, note="x")]}, {"ranges": [{"introduced": "1.0", "fixed": None}]},
            {"severity": 101}, {"severity": -1}, {"severity": "75"}, {"severity": 75.0},
            {"likelihood": 1001}, {"likelihood": -1}, {"likelihood": None},
            {"advisory_id": "A 1"}, {"advisory_id": ""}, {"advisory_id": "a" * 65}, {"advisory_id": "A/1"},
            {"package": "LIBZ"}, {"day": -1}, {"day": 3.0}, {"day": True}, {"extra": 1},
        ):
            self.is422(self.s.post("/advisories", dict(ADV, **change), token=FEED), change)
        for change in (
            {"ranges": [rng] * 10}, {"ranges": [{"introduced": None, "fixed": None}]},
            {"ranges": [{"introduced": "1.9.0", "fixed": "1.10.0"}]},
            {"severity": 0, "likelihood": 0}, {"severity": 100, "likelihood": 1000},
        ):
            body = dict(ADV, **change)
            body["advisory_id"] = "B%d" % self.s.n
            self.assertEqual(self.s.post("/advisories", body, token=FEED)[0], 201, change)

    def test_exploited(self):
        self.s.post("/advisories", ADV, token=FEED)
        r = self.s.post("/advisories/A1/exploited", {"day": 9}, token=FEED)
        self.assertEqual(r[0], 200)
        self.assertEqual(r[1]["advisory"]["exploited_day"], 9)
        self.assertEqual(r[1]["advisory"]["published_day"], 3)
        r = self.s.post("/advisories/A1/exploited", {"day": 10}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_exploited"))
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=OPS)[1]["advisory"]["exploited_day"], 9)
        # order: unknown path id (404) before a bad body and before a missing key
        r = self.s.call("POST", "/advisories/A9/exploited", body={"bad": 1}, token=FEED)
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        self.assertEqual(self.s.post("/advisories/A9/exploited", {"day": 9}, token=OPS)[0], 403)
        self.is422(self.s.post("/advisories/A1/exploited", {"day": 9, "x": 1}, token=FEED))

    def test_scan_and_record(self):
        for p, v in (("libz", "1.0.0"), ("libz", "1.2.0"), ("app", "2.0.0"), ("Zed".lower(), "0.1.0")):
            self.release(p, v)
        rec = self.s.call("GET", "/deployments/d1", token=OPS)
        self.assertEqual(rec, (200, {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                                                    "windows": [0, 3], "packages": [], "last_scan_day": None}}))
        body = {"day": 4, "packages": [{"package": "zed", "version": "0.1.0"}, {"package": "libz", "version": "1.0.0"},
                                       {"package": "app", "version": "2.0.0"}]}
        r = self.s.post("/deployments/d1/scans", body, token=SCAN)
        self.assertEqual(r[0], 200)
        self.assertEqual(r[1]["deployment"]["packages"], [{"ecosystem": "plain", "package": "app", "version": "2.0.0"},
                                                          {"ecosystem": "plain", "package": "libz", "version": "1.0.0"},
                                                          {"ecosystem": "plain", "package": "zed", "version": "0.1.0"}])
        self.assertEqual(r[1]["deployment"]["last_scan_day"], 4)
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=T1), r)
        # the list replaces everything; an empty list means it runs nothing
        r = self.s.post("/deployments/d1/scans", {"day": 5, "packages": [{"package": "libz", "version": "1.2.0"}]}, token=SCAN)
        self.assertEqual(r[1]["deployment"]["packages"], [{"ecosystem": "plain", "package": "libz", "version": "1.2.0"}])
        r = self.s.post("/deployments/d1/scans", {"day": 6, "packages": []}, token=SCAN)
        self.assertEqual((r[1]["deployment"]["packages"], r[1]["deployment"]["last_scan_day"]), ([], 6))

    def test_scan_refusals(self):
        self.release("libz", "1.0.0")
        one = {"package": "libz", "version": "1.0.0"}
        self.is422(self.s.post("/deployments/d1/scans", {"day": 1, "packages": [one, one]}, token=SCAN))
        self.is422(self.s.post("/deployments/d1/scans", {"day": 1, "packages": [one, {"package": "libz", "version": "1.1.0"}]}, token=SCAN))
        self.is422(self.s.post("/deployments/d1/scans", {"day": 1, "packages": [dict(one, x=1)]}, token=SCAN))
        self.is422(self.s.post("/deployments/d1/scans", {"day": 1}, token=SCAN))
        r = self.s.post("/deployments/d1/scans", {"day": 1, "packages": [{"package": "libz", "version": "1.1.0"}]}, token=SCAN)
        self.assertEqual((r[0], code(r)), (409, "unknown_release"))
        r = self.s.post("/deployments/d1/scans", {"day": 1, "packages": [{"package": "nope", "version": "1.0.0"}]}, token=SCAN)
        self.assertEqual((r[0], code(r)), (409, "unknown_release"))
        r = self.s.post("/deployments/d9/scans", {"day": 1, "packages": []}, token=SCAN)
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        self.assertEqual(self.s.post("/deployments/d1/scans", {"day": 1, "packages": []}, token=T1)[0], 403)
        # a refused scan changed nothing and did not raise the day
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=OPS)[1]["deployment"]["last_scan_day"], None)
        self.assertEqual(self.release("libz", "1.1.0", day=0)[0], 201)

    def test_other_teams_deployment_is_404(self):
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=T1)[0], 200)
        r = self.s.call("GET", "/deployments/d1", token=T2)
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        r = self.s.call("GET", "/deployments/zz", token=T2)
        self.assertEqual((r[0], code(r)), (404, "not_found"))
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=FEED)[0], 403)
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=SCAN)[0], 403)
        self.assertEqual(self.s.call("GET", "/deployments/d1")[0], 401)

    def test_changes(self):
        r = self.s.post("/deployments/d1/changes", {"day": 20, "criticality": 5, "windows": [1, 4]}, token=OPS)
        self.assertEqual(r[0], 200)
        self.assertEqual((r[1]["deployment"]["criticality"], r[1]["deployment"]["windows"]), (5, [1, 4]))
        r = self.s.post("/deployments/d1/changes", {"day": 21, "windows": [6]}, token=OPS)
        self.assertEqual((r[1]["deployment"]["criticality"], r[1]["deployment"]["windows"]), (5, [6]))
        r = self.s.post("/deployments/d1/changes", {"day": 22, "criticality": 1}, token=OPS)
        self.assertEqual((r[1]["deployment"]["criticality"], r[1]["deployment"]["windows"]), (1, [6]))
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=T1)[1], r[1])
        for body in ({"day": 23}, {"day": 23, "criticality": 0}, {"day": 23, "criticality": 6}, {"day": 23, "windows": []},
                     {"day": 23, "windows": [2, 2]}, {"day": 23, "windows": [7]}, {"criticality": 2},
                     {"day": 23, "criticality": 2, "team_id": "t2"}, {"day": 23, "windows": None}):
            self.is422(self.s.post("/deployments/d1/changes", body, token=OPS), body)
        self.assertEqual(self.s.post("/deployments/d9/changes", {"day": 23, "criticality": 2}, token=OPS)[0], 404)
        self.assertEqual(self.s.post("/deployments/d1/changes", {"day": 23, "criticality": 2}, token=T1)[0], 403)
        r = self.s.post("/deployments/d1/changes", {"day": 19, "criticality": 2}, token=OPS)
        self.assertEqual(code(r), "stale_time")
        # each value is kept with its day
        st = self.s.service.state
        self.assertEqual(st.values_on("d1", 19), (3, [0, 3]))
        self.assertEqual(st.values_on("d1", 20), (5, [1, 4]))
        self.assertEqual(st.values_on("d1", 21), (5, [6]))
        self.assertEqual(st.values_on("d1", 99), (1, [6]))

    def test_restart_keeps_group2_records(self):
        self.release("libz", "1.0.0")
        self.s.post("/advisories", ADV, token=FEED)
        self.s.post("/advisories/A1/exploited", {"day": 5}, token=FEED)
        scan = self.s.post("/deployments/d1/scans", {"day": 6, "packages": [{"package": "libz", "version": "1.0.0"}]},
                           token=SCAN, key="scan-1")
        self.s.post("/deployments/d1/changes", {"day": 7, "criticality": 4}, token=OPS)
        before = (self.s.call("GET", "/deployments/d1", token=OPS), self.s.call("GET", "/advisories/A1", token=OPS))
        for _ in range(2):
            self.s.restart()
            self.assertEqual((self.s.call("GET", "/deployments/d1", token=OPS),
                              self.s.call("GET", "/advisories/A1", token=OPS)), before)
            self.assertEqual(self.s.post("/deployments/d1/scans", {"day": 6, "packages": [{"package": "libz", "version": "1.0.0"}]},
                                         token=SCAN, key="scan-1"), scan)
            self.assertEqual(code(self.release("libz", "1.0.0", day=7)), "already_released")
            self.assertEqual(self.s.service.state.values_on("d1", 6), (3, [0, 3]))


if __name__ == "__main__":
    unittest.main()
