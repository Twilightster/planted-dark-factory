"""Stage 3, "Reading the past": `as_of` on GET /exposures, GET /summary and
GET /deployments/{deployment_id}.

Timeline T of RULES.md, every package in wren, fleet G (d1: team t1, criticality 3, every day
a window):
  day 0   releases libz 1.0.0, 1.0.5, 1.1.0; api 1.0.0 requiring libz [-, 2.0.0); api 1.1.0
  day 1   scan d1 [api 1.0.0, libz 1.0.0]
  day 2   advisory L9 on libz [-, 1.1.0), severity 95   -> (d1,L9) opens, fix_by 9, via [api]
  day 4   scan d1 [api 1.1.0, libz 1.0.5]               -> version 1.0.5, via [libz]
  day 5   L9 flagged exploited
  day 6   change d1: criticality 4, windows [1, 4]
  day 10  release libz 1.2.0
  day 12  scan d1 [api 1.1.0, libz 1.1.0]               -> (d1,L9) closes
The highest accepted day is 12."""
from __future__ import annotations

from api import (Case, EVERY_DAY, FEED, OPS, T1, T2, advise, change, flag, get, query, release,
                 req, rng)

READS = ("/exposures", "/summary", "/deployments/d1")
NOTHING = {"exposures": [], "has_more": False}


def row(version="1.0.0", via=("api",), exploited=False, overdue=False, deployment_id="d1",
        opened_day=2, fix_by=9) -> dict:
    return {"deployment_id": deployment_id, "advisory_id": "L9", "ecosystem": "wren",
            "package": "libz", "version": version, "via": list(via), "opened_day": opened_day,
            "fix_by": fix_by, "exploited": exploited, "overdue": overdue}


def summary(day, open_exposures=0, overdue=0, exploited_open=0, risk=0) -> dict:
    return {"day": day, "open_exposures": open_exposures, "overdue": overdue,
            "exploited_open": exploited_open, "risk": risk}


def d1(criticality, windows, last_scan_day, *packages) -> dict:
    return {"deployment_id": "d1", "team_id": "t1", "criticality": criticality,
            "windows": list(windows),
            "packages": [{"ecosystem": "wren", "package": p, "version": v} for p, v in packages],
            "last_scan_day": last_scan_day}


class Past(Case):
    def timeline(self, with_d2=False):
        self.released(("libz", "1.0.0"), ("libz", "1.0.5"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "2.0.0")]), ("api", "1.1.0"))
        self.runs("d1", 1, ("api", "1.0.0"), ("libz", "1.0.0"))
        if with_d2:
            self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(advise("L9", "wren", "libz", [rng(None, "1.1.0")], 2, severity=95), 201, "L9")
        self.runs("d1", 4, ("api", "1.1.0"), ("libz", "1.0.5"))
        self.ok(flag("L9", 5), 200, "L9 exploited on day 5")
        self.ok(change("d1", 6, criticality=4, windows=[1, 4]), 200, "the change of day 6")
        self.ok(release("wren", "libz", "1.2.0", 10), 201, "libz 1.2.0 on day 10")
        self.runs("d1", 12, ("api", "1.1.0"), ("libz", "1.1.0"))

    def at(self, as_of, token=OPS, **params) -> dict:
        """The body of GET /exposures?as_of=..."""
        got = self.status(query("/exposures", token, as_of=as_of, **params), 200,
                          f"GET /exposures as_of={as_of} {params}")
        return got.json

    def rows(self, as_of, token=OPS, **params) -> list:
        return self.at(as_of, token, **params)["exposures"]

    def the(self, as_of) -> dict:
        """The one exposure open at the end of day `as_of`."""
        rows = self.rows(as_of)
        self.assertEqual(len(rows), 1, f"one exposure open at the end of day {as_of} -> {rows}")
        return rows[0]

    def summary_at(self, as_of) -> dict:
        return self.status(query("/summary", as_of=as_of), 200, f"GET /summary as_of={as_of}").json

    def d1_at(self, as_of, token=OPS) -> dict:
        got = self.status(query("/deployments/d1", token, as_of=as_of), 200,
                          f"GET /deployments/d1 as_of={as_of}")
        return got.json["deployment"]


class Bounds(Past):
    def test_after_a_reset_only_day_0(self):                                  # S3-28
        self.assertEqual(self.at(0), NOTHING)
        self.assertEqual(self.summary_at(0), summary(0))
        self.assertEqual(self.d1_at(0), d1(3, EVERY_DAY, None))
        for path in READS:
            with self.subTest(path):
                self.refused(query(path, as_of=1), "the highest accepted day is 0")

    def test_from_0_to_the_highest_accepted_day(self):                        # S3-28
        self.timeline()
        for path in READS:
            for good in (0, 12):
                with self.subTest(path=path, as_of=good):
                    self.ok(query(path, as_of=good), 200, "a day from 0 to 12")
            for bad in ("13", "-1", "1.5", "abc", "", "1e1", "1000000"):
                with self.subTest(path=path, as_of=bad):
                    self.refused(query(path, as_of=bad), "not a day from 0 to 12")

    def test_the_bound_rises_with_each_accepted_day(self):                    # S3-28
        self.runs("d1", 5)
        for path in READS:
            with self.subTest(path):
                self.ok(query(path, as_of=5), 200, "a scan on day 5 was accepted")
                self.refused(query(path, as_of=6), "day 6 is not reached")
        self.released(("libz", "1.0.0"), day=6)
        self.assertEqual(self.at(6), NOTHING)
        self.refused(query("/exposures", as_of=7))

    def test_a_refused_request_does_not_raise_the_bound(self):                # S3-28
        self.timeline()
        self.error(release("wren", "libz", "1.1.0", 20), 409, "already_released", "day 20, 409")
        self.refused(release("wren", "libz", "one", 20), "day 20, 422")
        for path in READS:
            with self.subTest(path):
                self.refused(query(path, as_of=13), "the highest accepted day is still 12")
                self.ok(query(path, as_of=12), 200)
        self.released(("libz", "1.3.0"), day=20)
        self.assertEqual(self.at(13), NOTHING, "day 13 lies in the past now")
        self.assertEqual(self.summary_at(20), summary(20))
        self.refused(query("/exposures", as_of=21))


class Order(Past):
    def test_token_and_caller_come_first(self):                               # S3-29
        self.timeline()
        for path in READS:
            with self.subTest(path):
                self.error(get(path + "?as_of=99"), 401, "unauthenticated", "no token")
                self.error(get(path + "?as_of=99", "nobody"), 401, "unauthenticated")
                self.error(get(path + "?as_of=99", FEED), 403, "forbidden", "the feed reads nothing")
        self.error(get("/summary?as_of=99", T1), 403, "forbidden", "the summary is for ops")
        self.error(get("/summary?as_of=3", T1), 403, "forbidden")

    def test_limit_and_after_are_checked_too(self):                           # S3-29
        self.timeline()
        self.refused(query("/exposures", limit=0, as_of=0), "a bad limit")
        self.refused(query("/exposures", after="x", as_of=0), "a bad after")
        self.refused(query("/exposures", limit=5, after="d1/L9", as_of=99), "a bad as_of")
        self.refused(query("/exposures", limit=501, as_of=99))

    def test_a_bad_as_of_comes_before_an_unknown_deployment_in_the_query(self):  # S3-29
        self.timeline()
        self.refused(query("/exposures", deployment_id="nope", as_of=99),
                     "DECISIONS, Lead S3 reading 3: 422 before 404")
        self.refused(query("/exposures", T1, deployment_id="d2", as_of=99))
        self.error(query("/exposures", deployment_id="nope", as_of=3), 404, "not_found",
                   "a good as_of: as without as_of")
        self.error(query("/exposures", T1, deployment_id="d2", as_of=3), 404, "not_found",
                   "another team's deployment")

    def test_the_id_in_the_path_comes_before_as_of(self):                     # S3-29, S3-36
        self.timeline()
        self.error(query("/deployments/nope", as_of=99), 404, "not_found", "ids in the path first")
        self.error(query("/deployments/nope", as_of=3), 404, "not_found")
        self.error(query("/deployments/d1", T2, as_of=99), 404, "not_found",
                   "another team's deployment is not found, whatever as_of says")
        self.error(query("/deployments/d1", T2, as_of=3), 404, "not_found")


class Rows(Past):
    def test_the_exposures_open_at_the_end_of_that_day(self):                 # S3-30
        self.timeline()
        want = {0: [], 1: [], 2: [row()], 3: [row()],
                4: [row("1.0.5", ["libz"])],
                5: [row("1.0.5", ["libz"], exploited=True)],
                9: [row("1.0.5", ["libz"], exploited=True)],
                10: [row("1.0.5", ["libz"], exploited=True, overdue=True)],
                11: [row("1.0.5", ["libz"], exploited=True, overdue=True)],
                12: []}
        for as_of, rows in want.items():
            with self.subTest(as_of=as_of):
                self.assertEqual(self.at(as_of), {"exposures": rows, "has_more": False})

    def test_the_version_and_via_they_had_then(self):                         # S3-30
        self.timeline()
        then = self.the(3)
        self.assertEqual((then["version"], then["via"]), ("1.0.0", ["api"]),
                         "on day 3 d1 ran libz 1.0.0 under api 1.0.0")
        later = self.the(4)
        self.assertEqual((later["version"], later["via"]), ("1.0.5", ["libz"]),
                         "the scan of day 4 counts at the end of day 4")

    def test_without_as_of_the_fleet_as_it_is(self):                          # S3-30
        self.timeline()
        self.assertEqual(self.open_exposures(), [])
        self.assertEqual(self.rows(12), [])
        self.assertEqual(len(self.rows(11)), 1, "the past is still there")

    def test_exploited_is_judged_on_that_day(self):                           # S3-31
        self.timeline()
        self.assertEqual([self.the(day)["exploited"] for day in (2, 4, 5, 6, 11)],
                         [False, False, True, True, True], "exploited_day is 5")

    def test_overdue_is_judged_on_that_day(self):                             # S3-32
        self.timeline()
        self.assertEqual([self.the(day)["overdue"] for day in (3, 8, 9, 10, 11)],
                         [False, False, False, True, True],
                         "fix_by is 9: overdue from day 10, whatever the highest day is")

    def test_an_exposure_that_closed_and_a_new_one(self):                     # S3-34
        self.timeline()
        self.runs("d1", 13, ("api", "1.1.0"), ("libz", "1.0.5"))
        new = row("1.0.5", ["libz"], exploited=True, opened_day=13, fix_by=20)
        self.assertEqual(self.open_exposures(), [new], "a new exposure, opened on day 13")
        self.assertEqual(self.rows(13), [new])
        self.assertEqual(self.rows(12), [], "between the two there was none")
        self.assertEqual(self.rows(11), [row("1.0.5", ["libz"], exploited=True, overdue=True)],
                         "the old one keeps its opened_day 2 and fix_by 9")
        self.assertEqual(self.summary_at(13), summary(13, 1, 0, 1, 3800))
        self.assertEqual(self.summary_at(12), summary(12))

    def test_two_scans_on_one_day_the_last_one_counts(self):                  # S3-34
        self.timeline()
        self.runs("d3", 13, ("libz", "1.0.5"))
        self.assertEqual([one["deployment_id"] for one in self.rows(13)], ["d3"])
        self.runs("d3", 13)
        self.assertEqual(self.rows(13), [], "at the end of day 13 d3 runs nothing")
        got = self.status(query("/deployments/d3", as_of=13), 200).json["deployment"]
        self.assertEqual((got["packages"], got["last_scan_day"]), ([], 13))
        got = self.status(query("/deployments/d3", as_of=12), 200).json["deployment"]
        self.assertEqual((got["packages"], got["last_scan_day"]), ([], None))


class Summary(Past):
    def test_the_summary_of_each_day(self):                                   # S3-33
        self.timeline()
        want = {0: summary(0), 1: summary(1),
                2: summary(2, 1, 0, 0, 285), 3: summary(3, 1, 0, 0, 285),
                4: summary(4, 1, 0, 0, 285),
                5: summary(5, 1, 0, 1, 2850),
                6: summary(6, 1, 0, 1, 3800), 7: summary(7, 1, 0, 1, 3800),
                9: summary(9, 1, 0, 1, 3800),
                10: summary(10, 1, 1, 1, 19000), 11: summary(11, 1, 1, 1, 19000),
                12: summary(12)}
        for as_of, body in want.items():
            with self.subTest(as_of=as_of):
                self.assertEqual(self.summary_at(as_of), body)
        self.assertEqual(self.summary(), summary(12), "without as_of: the highest accepted day")

    def test_the_weights_use_the_criticality_of_that_day(self):               # S3-33
        self.timeline(with_d2=True)
        self.assertEqual(self.summary_at(3), summary(3, 2, 0, 0, 760), "3 x 95 + 5 x 95")
        self.assertEqual(self.summary_at(5), summary(5, 2, 0, 2, 7600), "both exploited")
        self.assertEqual(self.summary_at(6), summary(6, 2, 0, 2, 8550), "4 x 950 + 5 x 950")
        self.assertEqual(self.summary_at(10), summary(10, 2, 2, 2, 42750), "both overdue")
        self.assertEqual(self.summary_at(12), summary(12, 1, 1, 1, 23750), "d2 alone")
        self.assertEqual(self.summary(), summary(12, 1, 1, 1, 23750))


class OtherParameters(Past):
    D2 = dict(deployment_id="d2", via=["libz"])

    def test_deployment_limit_after_and_ecosystem(self):                      # S3-35
        self.timeline(with_d2=True)
        both = [row(), row(**self.D2)]
        self.assertEqual(self.at(3), {"exposures": both, "has_more": False})
        self.assertEqual(self.at(3, deployment_id="d2"),
                         {"exposures": both[1:], "has_more": False})
        self.assertEqual(self.at(3, limit=1), {"exposures": both[:1], "has_more": True})
        self.assertEqual(self.at(3, limit=1, after="d1/L9"),
                         {"exposures": both[1:], "has_more": False})
        self.assertEqual(self.at(3, limit=2), {"exposures": both, "has_more": False})
        self.assertEqual(self.at(3, ecosystem="heron"), NOTHING)
        self.assertEqual(self.at(3, ecosystem="wren"), {"exposures": both, "has_more": False})

    def test_the_page_is_cut_from_the_exposures_of_that_day(self):            # S3-35
        self.timeline(with_d2=True)
        late = row(exploited=True, overdue=True, **self.D2)
        self.assertEqual(self.at(12, limit=1), {"exposures": [late], "has_more": False},
                         "on day 12 only (d2,L9) is open")
        self.assertEqual(self.at(12, after="d1/L9"), {"exposures": [late], "has_more": False})
        self.assertEqual(self.at(12, deployment_id="d1"), NOTHING)
        self.assertEqual(self.at(11, limit=1)["has_more"], True, "on day 11 both are open")

    def test_a_team_reads_its_own_past(self):                                 # S3-35
        self.timeline(with_d2=True)
        self.assertEqual(self.rows(3, T1), [row()])
        self.assertEqual(self.rows(3, T2), [row(**self.D2)])
        self.assertEqual(self.rows(12, T1), [])
        self.assertEqual(self.rows(3, T2, deployment_id="d2"), [row(**self.D2)])
        self.error(query("/exposures", T1, as_of=3, deployment_id="d2"), 404, "not_found")
        self.refused(query("/exposures", T1, as_of=13), "the same bound for a team")


class Deployment(Past):
    def test_the_deployment_of_each_day(self):                                # S3-36
        self.timeline()
        first = (("api", "1.0.0"), ("libz", "1.0.0"))
        second = (("api", "1.1.0"), ("libz", "1.0.5"))
        want = {0: d1(3, EVERY_DAY, None),
                1: d1(3, EVERY_DAY, 1, *first), 3: d1(3, EVERY_DAY, 1, *first),
                4: d1(3, EVERY_DAY, 4, *second), 5: d1(3, EVERY_DAY, 4, *second),
                6: d1(4, [1, 4], 4, *second), 11: d1(4, [1, 4], 4, *second),
                12: d1(4, [1, 4], 12, ("api", "1.1.0"), ("libz", "1.1.0"))}
        for as_of, record in want.items():
            with self.subTest(as_of=as_of):
                self.assertEqual(self.d1_at(as_of), record)
        self.assertEqual(self.deployment("d1"), want[12], "without as_of: as it is")

    def test_the_same_bounds(self):                                           # S3-36
        self.timeline()
        for bad in ("13", "-1", "x", ""):
            with self.subTest(as_of=bad):
                self.refused(query("/deployments/d1", as_of=bad))
                self.refused(query("/deployments/d1", T1, as_of=bad))

    def test_the_team_reads_its_own(self):                                    # S3-36
        self.timeline()
        self.assertEqual(self.d1_at(3, T1), d1(3, EVERY_DAY, 1, ("api", "1.0.0"), ("libz", "1.0.0")))
        self.error(query("/deployments/d1", T2, as_of=3), 404, "not_found")

    def test_a_change_of_one_field_keeps_the_other(self):                     # S3-36
        self.ok(change("d1", 2, windows=[0, 3]), 200, "windows on day 2")
        self.ok(change("d1", 5, criticality=2), 200, "criticality on day 5")
        self.ok(change("d1", 5, criticality=1), 200, "and again on day 5")
        seen = [(self.d1_at(day)["criticality"], self.d1_at(day)["windows"]) for day in (1, 2, 4, 5)]
        self.assertEqual(seen, [(3, EVERY_DAY), (3, [0, 3]), (3, [0, 3]), (1, [0, 3])],
                         "at the end of day 5 the second change of that day counts")
