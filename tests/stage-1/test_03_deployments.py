"""Group 3: scans, the deployment record, changes.

RULES.md rows: S1-01 (scan part), S1-13 (scan refusals), S1-19 (package order), S1-23,
S1-40..S1-44.
"""
from api import OPS, SCANNER, T1, T2, Case, change, get, post, release, reset, scan

D1 = {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]}


def entry(package, version):
    return {"package": package, "version": version}


class Scans(Case):
    def setUp(self):
        super().setUp()
        for package, version in (("libz", "1.0.0"), ("libz", "1.2.0"), ("libq", "2.0.0")):
            self.status(release(package, version, 0), 201)

    def test_a_scan_is_answered_with_the_deployment(self):                  # S1-40
        got = self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        want = {**D1, "packages": [entry("libz", "1.0.0")], "last_scan_day": 4}
        self.assertEqual(got.json, {"deployment": want})
        self.assertEqual(self.status(get("/deployments/d1", OPS), 200).json, {"deployment": want})
        self.assertEqual(self.status(get("/deployments/d1", T1), 200).json, {"deployment": want})

    def test_a_scan_replaces_everything_the_deployment_runs(self):          # S1-40
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        got = self.status(scan("d1", 5, {"libq": "2.0.0"}), 200)
        self.assertEqual(got.json["deployment"]["packages"], [entry("libq", "2.0.0")])
        self.assertEqual(got.json["deployment"]["last_scan_day"], 5)
        got = self.status(scan("d1", 6, {"libq": "2.0.0", "libz": "1.2.0"}), 200)
        self.assertEqual(got.json["deployment"]["packages"],
                         [entry("libq", "2.0.0"), entry("libz", "1.2.0")])
        got = self.status(scan("d1", 6, []), 200, "an empty list, on the same day")
        self.assertEqual(got.json, {"deployment": {**D1, "packages": [], "last_scan_day": 6}})
        self.assertEqual(self.deployment("d1"), {**D1, "packages": [], "last_scan_day": 6})

    def test_a_scan_touches_one_deployment(self):                           # S1-40
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        self.status(scan("d2", 5, {"libq": "2.0.0"}), 200)
        self.assertEqual(self.deployment("d1")["packages"], [entry("libz", "1.0.0")])
        self.assertEqual(self.deployment("d1")["last_scan_day"], 4)
        self.assertEqual(self.deployment("d2", T2)["packages"], [entry("libq", "2.0.0")])
        self.assertEqual(self.deployment("d2")["last_scan_day"], 5)
        self.assertEqual(self.deployment("d3")["packages"], [])
        self.assertIsNone(self.deployment("d3")["last_scan_day"])

    def test_packages_come_back_in_package_order(self):                     # S1-43, S1-19
        names = ["zlib", "liba", "lib-a", "lib0", "lib", "0lib", "lib-", "li"]
        for name in names:
            self.status(release(name, "1.0.0", 0), 201)
        got = self.status(scan("d1", 1, [entry(name, "1.0.0") for name in names]), 200)
        order = ["0lib", "li", "lib", "lib-", "lib-a", "lib0", "liba", "zlib"]
        self.assertEqual([p["package"] for p in got.json["deployment"]["packages"]], order)
        self.assertEqual([p["package"] for p in self.deployment("d1")["packages"]], order)

    def test_thirty_packages(self):                                         # §2 data volume
        names = [f"pkg-{i}" for i in range(30)]
        for name in names:
            self.status(release(name, "3.2.1", 0), 201)
        got = self.status(scan("d1", 1, [entry(name, "3.2.1") for name in names]), 200)
        self.assertEqual(got.json["deployment"]["packages"],
                         [entry(name, "3.2.1") for name in sorted(names)])

    def test_a_package_listed_twice_is_refused(self):                       # S1-41
        self.status(scan("d1", 4, {"libq": "2.0.0"}), 200)
        for name, packages in (
                ("same version", [entry("libz", "1.0.0"), entry("libz", "1.0.0")]),
                ("two versions", [entry("libz", "1.0.0"), entry("libz", "1.2.0")]),
                ("apart", [entry("libz", "1.0.0"), entry("libq", "2.0.0"), entry("libz", "1.2.0")])):
            with self.subTest(name):
                self.error(scan("d1", 5, packages), 422, "validation_failed", name)
        self.assertEqual(self.deployment("d1"),
                         {**D1, "packages": [entry("libq", "2.0.0")], "last_scan_day": 4})

    def test_what_was_not_released_is_unknown_release(self):                # S1-42, S1-13
        self.status(scan("d1", 4, {"libq": "2.0.0"}), 200)
        for name, packages in (
                ("version not released", {"libz": "1.0.1"}),
                ("package without a release", {"libx": "1.0.0"}),
                ("version of another package", {"libz": "2.0.0"}),
                ("one released, one not", {"libz": "1.0.0", "libq": "2.0.1"}),
                ("one not, one released", {"liba": "1.0.0", "libz": "1.0.0"})):
            with self.subTest(name):
                self.error(scan("d1", 9, packages), 409, "unknown_release", name)
        self.assertEqual(self.deployment("d1"),
                         {**D1, "packages": [entry("libq", "2.0.0")], "last_scan_day": 4})
        # the refusals with day 9 did not raise the highest day
        self.status(scan("d1", 5, {"libz": "1.0.0"}), 200)

    def test_the_body_of_a_scan(self):                                      # S1-21, S1-22, S1-14
        self.status(scan("d1", 4, {"libq": "2.0.0"}), 200)
        ok = entry("libz", "1.0.0")
        bad = [
            ("no packages", {"day": 5}),
            ("no day", {"packages": [ok]}),
            ("packages null", {"day": 5, "packages": None}),
            ("packages an object", {"day": 5, "packages": {"libz": "1.0.0"}}),
            ("packages a string", {"day": 5, "packages": "libz"}),
            ("an entry that is a string", {"day": 5, "packages": ["libz"]}),
            ("an entry that is a pair", {"day": 5, "packages": [["libz", "1.0.0"]]}),
            ("an entry without version", {"day": 5, "packages": [{"package": "libz"}]}),
            ("an entry without package", {"day": 5, "packages": [{"version": "1.0.0"}]}),
            ("an entry with an extra field", {"day": 5, "packages": [{**ok, "x": 1}]}),
            ("second entry with an extra field",
             {"day": 5, "packages": [entry("libq", "2.0.0"), {**ok, "day": 5}]}),
            ("extra field at the top", {"day": 5, "packages": [ok], "deployment_id": "d1"}),
            ("version 1.0", {"day": 5, "packages": [entry("libz", "1.0")]}),
            ("version 01.0.0", {"day": 5, "packages": [entry("libz", "01.0.0")]}),
            ("version a number", {"day": 5, "packages": [entry("libz", 1)]}),
            ("version null", {"day": 5, "packages": [entry("libz", None)]}),
            ("package in capitals", {"day": 5, "packages": [entry("LIBZ", "1.0.0")]}),
            ("package a number", {"day": 5, "packages": [entry(5, "1.0.0")]}),
            ("day -1", {"day": -1, "packages": [ok]}),
            ("day text", {"day": "5", "packages": [ok]}),
            ("day 5.5", {"day": 5.5, "packages": [ok]}),
            ("day true", {"day": True, "packages": [ok]}),
        ]
        for name, body in bad:
            with self.subTest(name):
                self.error(post("/deployments/d1/scans", SCANNER, body), 422, "validation_failed",
                           name)
        for name, raw in (("empty", b""), ("a list", b"[]"), ("cut short", b'{"day": 5,')):
            with self.subTest(name):
                self.error(post("/deployments/d1/scans", SCANNER, raw=raw), 422,
                           "validation_failed", name)
        self.assertEqual(self.deployment("d1"),
                         {**D1, "packages": [entry("libq", "2.0.0")], "last_scan_day": 4})

    def test_an_unknown_deployment_is_404(self):                            # S1-23, S1-24 d
        self.error(scan("nope", 0, []), 404, "not_found")
        self.error(scan("D1", 0, []), 404, "not_found", "ids are case-sensitive")
        self.error(post("/deployments/nope/scans", SCANNER, {}), 404, "not_found",
                   "the path id is checked before the body")
        # Lead ruling in DECISIONS.md: the path id is checked before the key as well
        self.error(post("/deployments/nope/scans", SCANNER, {"day": 0, "packages": []}, key=None),
                   404, "not_found")

    def test_a_stale_scan_changes_nothing(self):                            # S1-12
        self.status(scan("d1", 4, {"libq": "2.0.0"}), 200)
        self.error(scan("d1", 3, {"libz": "1.0.0"}), 409, "stale_time")
        self.error(scan("d2", 3, {"libz": "1.0.0"}), 409, "stale_time")
        self.assertEqual(self.deployment("d1"),
                         {**D1, "packages": [entry("libq", "2.0.0")], "last_scan_day": 4})
        self.assertIsNone(self.deployment("d2")["last_scan_day"])

    def test_a_reset_empties_the_deployments(self):                         # S1-25
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        self.status(reset(), 204)
        self.assertEqual(self.deployment("d1"), {**D1, "packages": [], "last_scan_day": None})
        self.error(scan("d1", 0, {"libz": "1.0.0"}), 409, "unknown_release",
                   "the releases are gone")


class Changes(Case):
    def test_a_change_gives_new_values(self):                               # S1-44
        got = self.status(change("d1", 20, criticality=5, windows=[1, 4]), 200)
        want = {**D1, "criticality": 5, "windows": [1, 4], "packages": [], "last_scan_day": None}
        self.assertEqual(got.json, {"deployment": want})
        self.assertEqual(self.status(get("/deployments/d1", T1), 200).json, {"deployment": want})

    def test_one_of_the_two_is_enough(self):                                # S1-44
        got = self.status(change("d1", 20, criticality=1), 200)
        self.assertEqual((got.json["deployment"]["criticality"], got.json["deployment"]["windows"]),
                         (1, [0, 3]))
        got = self.status(change("d1", 21, windows=[6]), 200)
        self.assertEqual((got.json["deployment"]["criticality"], got.json["deployment"]["windows"]),
                         (1, [6]))
        got = self.status(change("d1", 21, windows=[0, 1, 2, 3, 4, 5, 6]), 200)
        self.assertEqual(got.json["deployment"]["windows"], [0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(self.deployment("d2")["criticality"], 5)        # d2 is untouched

    def test_a_change_keeps_what_the_deployment_runs(self):                 # S1-01
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(scan("d1", 2, {"libz": "1.0.0"}), 200)
        got = self.status(change("d1", 3, criticality=4), 200)
        self.assertEqual(got.json, {"deployment": {
            **D1, "criticality": 4, "packages": [{"package": "libz", "version": "1.0.0"}],
            "last_scan_day": 2}})

    def test_changes_that_are_refused(self):                                # S1-44, S1-21, S1-22
        bad = [
            ("day only", {"day": 22}),
            ("nothing", {}),
            ("no day", {"criticality": 2}),
            ("criticality 0", {"day": 22, "criticality": 0}),
            ("criticality 6", {"day": 22, "criticality": 6}),
            ("criticality text", {"day": 22, "criticality": "2"}),
            ("criticality 2.5", {"day": 22, "criticality": 2.5}),
            ("criticality true", {"day": 22, "criticality": True}),
            ("criticality null", {"day": 22, "criticality": None}),
            ("windows empty", {"day": 22, "windows": []}),
            ("windows 7", {"day": 22, "windows": [7]}),
            ("windows -1", {"day": 22, "windows": [-1]}),
            ("windows repeated", {"day": 22, "windows": [1, 1]}),
            ("windows a number", {"day": 22, "windows": 1}),
            ("windows text entries", {"day": 22, "windows": ["1"]}),
            ("windows null", {"day": 22, "windows": None}),
            ("good criticality, bad windows", {"day": 22, "criticality": 2, "windows": [9]}),
            ("bad criticality, good windows", {"day": 22, "criticality": 9, "windows": [1]}),
            ("unknown field", {"day": 22, "criticality": 2, "team_id": "t2"}),
            ("day -1", {"day": -1, "criticality": 2}),
            ("day text", {"day": "22", "criticality": 2}),
        ]
        for name, body in bad:
            with self.subTest(name):
                self.error(post("/deployments/d1/changes", OPS, body), 422, "validation_failed",
                           name)
        self.assertEqual(self.deployment("d1"), {**D1, "packages": [], "last_scan_day": None})
        self.status(change("d1", 0, criticality=2), 200, "the refusals did not raise the day")

    def test_an_unknown_deployment_is_404(self):                            # S1-23
        self.error(change("nope", 0, criticality=2), 404, "not_found")
        self.error(post("/deployments/nope/changes", OPS, {}), 404, "not_found",
                   "the path id is checked before the body")

    def test_a_stale_change_changes_nothing(self):                          # S1-12
        self.status(change("d1", 20, criticality=5), 200)
        self.error(change("d1", 19, criticality=1), 409, "stale_time")
        self.error(change("d2", 19, windows=[1]), 409, "stale_time")
        self.assertEqual(self.deployment("d1")["criticality"], 5)
        self.assertEqual(self.deployment("d2")["windows"], [0, 1, 2, 3, 4, 5, 6])


if __name__ == "__main__":
    import unittest
    unittest.main()
