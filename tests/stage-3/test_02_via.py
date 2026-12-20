"""Stage 3, "Top-level packages": requires on a deployment, top-level, and `via` on every
exposure: the top-level packages that reach the exposure's package, in package order, without
repeats, `[]` when none reaches it."""
from __future__ import annotations

from api import (Case, ROW_FIELDS, OPS, T1, T2, advise, l1, req, rng)


class RequiresOnADeployment(Case):
    def test_the_release_of_the_version_the_deployment_runs_decides(self):    # S3-10
        self.released(("api", "1.0", [req("libz", None, "2.0")]), ("api", "2.0"), ("libz", "1.9"),
                      ecosystem="heron")
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201, "H1")
        self.runs("d1", 0, ("api", "1.0.0"), ("libz", "1.9"), ecosystem="heron")
        self.assertEqual(self.via("d1", "H1"), ["api"],
                         "1.0.0 is the same version as the released 1.0, which requires libz")
        self.runs("d1", 1, ("api", "2.0"), ("libz", "1.9"), ecosystem="heron")
        self.assertEqual(self.via("d1", "H1"), ["libz"], "api 2.0 requires nothing")

    def test_a_requirement_counts_whether_or_not_it_holds(self):              # S3-13
        self.released(("api", "1.0.0", [req("libz", "2.0.0", None)]), ("libz", "1.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("api", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["api"],
                         "api requires libz, though libz 1.0.0 is outside [2.0.0, -)")


class Via(Case):
    def test_the_exposure_of_the_text(self):                                  # S3-11
        self.released(("api", "1.0.0", [req("libz", None, "2.0.0")]),
                      ("worker", "1.0.0", [req("libz", None, "2.0.0")]), ("libz", "1.4.0"))
        self.ok(advise("A1", "wren", "libz", [rng(None, "1.5.0")], 2), 201, "A1 on day 2")
        self.runs("d1", 2, ("libz", "1.4.0"), ("api", "1.0.0"), ("worker", "1.0.0"))
        row = self.row("d1", "A1")
        self.assertEqual(row, {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "wren",
                               "package": "libz", "version": "1.4.0", "via": ["api", "worker"],
                               "opened_day": 2, "fix_by": 32, "exploited": False,
                               "overdue": False})

    def test_a_top_level_package_is_its_own_via(self):                        # S3-11
        self.released(("api", "1.0.0", [req("libz")]), ("worker", "1.0.0", [req("libz")]),
                      ("libz", "1.4.0"))
        self.ok(advise("B1", "wren", "api", [rng(None, "2.0.0")]), 201, "B1 on api")
        self.runs("d1", 0, ("libz", "1.4.0"), ("api", "1.0.0"), ("worker", "1.0.0"))
        self.assertEqual(self.via("d1", "B1"), ["api"])

    def test_a_chain_and_two_paths_name_the_top_once(self):                   # S3-12
        self.released(("app", "1.0.0", [req("mid"), req("libz")]), ("mid", "1.0.0", [req("libz")]),
                      ("libz", "1.0.0"))
        self.ok(l1(), 201, "L1 on libz")
        self.ok(advise("M1", "wren", "mid", [rng(None, "2.0.0")]), 201, "M1 on mid")
        self.ok(advise("P1", "wren", "app", [rng(None, "2.0.0")]), 201, "P1 on app")
        self.runs("d1", 0, ("app", "1.0.0"), ("mid", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["app"],
                         "app reaches libz twice and is named once; mid is not top-level")
        self.assertEqual(self.via("d1", "M1"), ["app"], "mid is required by app")
        self.assertEqual(self.via("d1", "P1"), ["app"], "app is top-level")

    def test_a_long_chain(self):                                              # S3-12
        self.released(("p1", "1.0.0", [req("p2")]), ("p2", "1.0.0", [req("p3")]),
                      ("p3", "1.0.0", [req("p4")]), ("p4", "1.0.0", [req("libz")]),
                      ("libz", "1.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("p4", "1.0.0"), ("p3", "1.0.0"), ("libz", "1.0.0"), ("p2", "1.0.0"),
                  ("p1", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["p1"])

    def test_only_packages_the_deployment_runs_carry_a_path(self):            # S3-13
        self.released(("app", "1.0.0", [req("mid")]), ("mid", "1.0.0", [req("libz")]),
                      ("libz", "1.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("app", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["libz"],
                         "d1 does not run mid, so nothing d1 runs requires libz")
        self.runs("d2", 0, ("app", "1.0.0"), ("mid", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.via("d2", "L1"), ["app"], "d2 runs mid as well")
        self.assertEqual(self.via("d1", "L1"), ["libz"], "each deployment by what it runs")

    def test_a_cycle_has_no_top_level_package(self):                          # S3-14
        self.released(("aa", "1.0.0", [req("bb")]), ("bb", "1.0.0", [req("aa")]),
                      ("cc", "1.0.0", [req("aa")]))
        self.ok(advise("C1", "wren", "aa", [rng(None, "2.0.0")]), 201, "C1 on aa")
        self.ok(advise("C2", "wren", "bb", [rng(None, "2.0.0")]), 201, "C2 on bb")
        self.runs("d1", 0, ("aa", "1.0.0"), ("bb", "1.0.0"))
        self.assertEqual(self.via("d1", "C1"), [], "aa and bb require each other")
        self.assertEqual(self.via("d1", "C2"), [])
        self.runs("d2", 0, ("aa", "1.0.0"), ("bb", "1.0.0"), ("cc", "1.0.0"))
        self.assertEqual(self.via("d2", "C1"), ["cc"], "cc is top-level and reaches aa")
        self.assertEqual(self.via("d2", "C2"), ["cc"], "and bb through aa")
        self.assertEqual(self.via("d1", "C1"), [])

    def test_via_is_in_package_order(self):                                   # S3-15
        self.released(("b", "1.0.0", [req("libz")]), ("ab", "1.0.0", [req("libz")]),
                      ("a-b", "1.0.0", [req("libz")]), ("a", "1.0.0", [req("libz")]),
                      ("libz", "1.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("b", "1.0.0"), ("ab", "1.0.0"), ("a-b", "1.0.0"), ("a", "1.0.0"),
                  ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["a", "a-b", "ab", "b"])

    def test_a_requirement_stays_in_its_ecosystem(self):                      # S3-16
        self.released(("api", "1.0.0", [req("libz")]), ("libz", "1.0.0"))
        self.released(("libz", "1.9"), ecosystem="heron")
        self.ok(l1(), 201, "L1 on wren libz")
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201, "H1 on heron libz")
        self.runs("d1", 0, ("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0"),
                  ("heron", "libz", "1.9"))
        self.assertEqual(self.via("d1", "L1"), ["api"])
        self.assertEqual(self.via("d1", "H1"), ["libz"], "wren api does not require heron libz")


class ViaFollowsTheScans(Case):
    def test_a_scan_changes_via_and_not_the_exposure(self):                   # S3-17
        self.released(("libz", "1.0.0"), ("libz", "1.0.5"),
                      ("api", "1.0.0", [req("libz", None, "2.0.0")]), ("api", "1.1.0"))
        self.runs("d1", 1, ("api", "1.0.0"), ("libz", "1.0.0"))
        self.ok(advise("L9", "wren", "libz", [rng(None, "1.1.0")], 2, severity=95), 201, "L9")
        row = self.row("d1", "L9")
        self.assertEqual((row["version"], row["via"], row["opened_day"], row["fix_by"]),
                         ("1.0.0", ["api"], 2, 9))
        self.runs("d1", 4, ("api", "1.1.0"), ("libz", "1.0.5"))
        row = self.row("d1", "L9")
        self.assertEqual((row["version"], row["via"], row["opened_day"], row["fix_by"]),
                         ("1.0.5", ["libz"], 2, 9), "the same exposure, with what d1 runs now")

    def test_a_later_release_of_a_client_changes_via_from_then_on(self):      # S3-17
        self.released(("libz", "1.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["libz"])
        self.released(("api", "1.0.0", [req("libz")]), day=3)
        self.assertEqual(self.via("d1", "L1"), ["libz"], "d1 does not run api yet")
        self.runs("d1", 5, ("libz", "1.0.0"), ("api", "1.0.0"))
        row = self.row("d1", "L1")
        self.assertEqual((row["via"], row["opened_day"]), (["api"], 0))


class EveryExposure(Case):
    def test_every_exposure_carries_via(self):                                # S3-18
        self.released(("libz", "1.0.0"), ecosystem="plain")
        self.released(("libz", "1.0.0"), ("api", "1.0.0", [req("libz")]))
        self.ok(advise("P9", None, "libz", [rng(None, "1.1.0")]), 201, "P9 on plain libz")
        self.ok(l1(), 201, "L1 on wren libz")
        self.ok(advise("B1", "wren", "api", [rng(None, "2.0.0")]), 201, "B1 on wren api")
        self.runs("d3", 0, (None, "libz", "1.0.0"))
        self.runs("d1", 0, ("wren", "libz", "1.0.0"), ("wren", "api", "1.0.0"))
        self.runs("d2", 0, ("wren", "libz", "1.0.0"))
        want = {("d1", "B1"): ["api"], ("d1", "L1"): ["api"], ("d2", "L1"): ["libz"],
                ("d3", "P9"): ["libz"]}
        rows = self.open_exposures()
        self.assertEqual([(r["deployment_id"], r["advisory_id"]) for r in rows], sorted(want))
        for row in rows:
            with self.subTest(row=row):
                self.assertEqual(set(row), ROW_FIELDS)
                self.assertEqual(row["via"], want[row["deployment_id"], row["advisory_id"]])

    def test_via_is_there_with_every_query_parameter_and_caller(self):        # S3-18
        self.released(("libz", "1.0.0"), ecosystem="plain")
        self.released(("libz", "1.0.0"), ("api", "1.0.0", [req("libz")]))
        self.ok(advise("P9", None, "libz", [rng(None, "1.1.0")]), 201, "P9")
        self.ok(l1(), 201, "L1")
        self.runs("d3", 0, (None, "libz", "1.0.0"))
        self.runs("d1", 0, ("wren", "libz", "1.0.0"), ("wren", "api", "1.0.0"))
        self.runs("d2", 0, ("wren", "libz", "1.0.0"))
        self.assertEqual(self.via("d3", "P9", deployment_id="d3"), ["libz"])
        self.assertEqual(self.via("d3", "P9", ecosystem="plain"), ["libz"])
        self.assertEqual(self.via("d1", "L1", limit=1), ["api"])
        self.assertEqual(self.via("d2", "L1", after="d1/L1"), ["libz"])
        self.assertEqual(self.row("d1", "L1", token=T1)["via"], ["api"], "t1 reads its own")
        self.assertEqual(self.row("d2", "L1", token=T2)["via"], ["libz"], "t2 reads its own")
        self.assertEqual(self.row("d3", "P9", token=T1)["via"], ["libz"])
        self.assertEqual(self.open_exposures(OPS, ecosystem="heron"), [])
