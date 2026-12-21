"""Stage 4, "Reading what was known": RULES.md S4-25 to S4-27.

Timeline V (RULES.md, api.py), in the order the service accepts the requests:
  1  day 0   releases libz 1.0.0, 1.1.0, 1.2.0
  2  day 1   scan d1 [libz 1.0.0]
  3  day 3   A1: libz below 1.1.0, severity 75      -> (d1,A1) opens on day 3
  4  day 10  scan d1 [libz 1.1.0]                   -> closes
  5  day 12  amendment of A1: severity 95
  6  day 6   late scan d1 [libz 1.2.0]
  7  day 13  scan d2 [libz 1.0.0]                   -> (d2,A1) opens on day 13, fix_by 20
  8  day 15  flag A1, since 9
  9  day 16  acceptance of (d2,A1) until 18
With `known=k` the requests made are those accepted before the first one with a day above k.
"""
from __future__ import annotations

from api import (Case, OPS, T1, T2, a1, accept, amend, flag, flag_since, query, scan, totals,
                 xrow)

D1_ROW = xrow("d1", "1.0.0", 3, 33)


class Known(Case):
    def test_s4_25_known_goes_with_as_of_and_lies_between_it_and_the_highest_day(self):
        self.timeline_v()
        for path in ("/exposures", "/summary"):
            for as_of, known in ((5, 5), (5, 16), (16, 16), (0, 0), (0, 16)):
                with self.subTest(path=path, as_of=as_of, known=known):
                    self.ok(query(path, OPS, as_of=as_of, known=known), 200,
                            f"{path}?as_of={as_of}&known={known}")
            bad = [dict(as_of=5, known=4), dict(as_of=5, known=17), dict(known=5),
                   dict(known=16), dict(as_of=5, known="x"), dict(as_of=5, known=-1),
                   dict(as_of=5, known="5.0"), dict(as_of=5, known=""),
                   dict(as_of=17, known=17), dict(as_of="x", known=5),
                   dict(as_of=16, known=15)]
            for params in bad:
                with self.subTest(path=path, **params):
                    self.refused(query(path, OPS, **params), f"{path} with {params}")
        self.refused(query("/exposures", OPS, limit=0, as_of=5, known=5), "limit 0")
        self.refused(query("/exposures", T1, as_of=5, known=4), "a team as well")
        self.error(query("/summary", T1, as_of=5, known=4), 403, "forbidden",
                   "the caller before the query")
        self.error(query("/summary", T1, as_of=5, known=5), 403, "forbidden", "summary is ops'")
        self.error(query("/exposures", None, as_of=5, known=4), 401, "unauthenticated")

    def test_s4_26_known_cuts_by_the_order_of_acceptance(self):
        self.timeline_v()
        late = "the late scan of day 6 was accepted after the first request of day 12"
        self.assertEqual(self.listed(as_of=6, known=11), [D1_ROW], late)
        self.assertEqual(self.totals(as_of=6, known=11), totals(6, 1, 0, 0, 225), late)
        self.assertEqual(self.listed(as_of=6, known=12), [],
                         "it was accepted before the first request above day 12")
        self.assertEqual(self.totals(as_of=6, known=12), totals(6))
        self.assertEqual(self.listed(as_of=6, known=6), [D1_ROW], "requests 1 to 3")
        self.assertEqual(self.listed(as_of=6, known=9), [D1_ROW], "requests 1 to 3")
        self.assertEqual(self.listed(as_of=9, known=11), [D1_ROW], "requests 1 to 4")
        self.assertEqual(self.listed(as_of=10, known=10), [], "the scan of day 10 is known")
        self.assertEqual(self.listed(as_of=1, known=1), [], "A1 is not yet published")
        self.assertEqual(self.listed(as_of=3, known=3), [D1_ROW])
        self.assertEqual(self.listed(as_of=5, known=9), [D1_ROW])
        self.assertEqual(self.listed(as_of=12, known=12), [])
        self.assertEqual(self.totals(as_of=12, known=12), totals(12))
        d2_row = xrow("d2", "1.0.0", 13, 20)
        for known in (13, 14):
            self.assertEqual(self.listed(as_of=13, known=known), [d2_row],
                             f"known {known}: the flag of day 15 is not known")
            self.assertEqual(self.totals(as_of=13, known=known), totals(13, 1, 0, 0, 475))
        flagged = xrow("d2", "1.0.0", 13, 20, exploited=True)
        self.assertEqual(self.listed(as_of=13, known=15), [flagged],
                         "known 15: exploited since day 9")
        self.assertEqual(self.totals(as_of=13, known=15), totals(13, 1, 0, 1, 4750))
        self.assertEqual(self.listed(as_of=15, known=15), [flagged],
                         "known 15: the acceptance of day 16 is not known")
        self.assertEqual(self.listed(as_of=16, known=16), self.listed())
        self.assertEqual(self.listed(as_of=16, known=16),
                         [xrow("d2", "1.0.0", 13, 20, exploited=True, accepted_until=18)])
        self.assertEqual(self.totals(as_of=16, known=16), totals(16, 1, 0, 1, 0))

    def test_s4_26_known_also_cuts_amendments_flags_and_acceptances(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1, severity 75")
        self.ok(amend("A1", 12, severity=95), 200, "severity 95 on day 12")
        self.ok(accept("d1", "A1", 20, 14), 201, "accepted on day 14 until 20")
        self.ok(flag_since("A1", 16, 5), 200, "flag on day 16, since 5")
        self.assertEqual(self.listed(as_of=11, known=11), [D1_ROW], "before the amendment")
        self.assertEqual(self.totals(as_of=11, known=11), totals(11, 1, 0, 0, 225))
        self.assertEqual(self.listed(as_of=11), [xrow("d1", "1.0.0", 3, 33, exploited=True)],
                         "day 11 as known now: severity 75 that day, exploited since day 5")
        self.assertEqual(self.totals(as_of=11), totals(11, 1, 0, 1, 2250))
        for known in (12, 13):
            self.assertEqual(self.listed(as_of=12, known=known),
                             [xrow("d1", "1.0.0", 3, 10, overdue=True)],
                             f"known {known}: amended, not flagged, not accepted")
            self.assertEqual(self.totals(as_of=12, known=known), totals(12, 1, 1, 0, 1425))
        self.assertEqual(self.listed(as_of=12),
                         [xrow("d1", "1.0.0", 3, 10, exploited=True, overdue=True)])
        self.assertEqual(self.totals(as_of=12), totals(12, 1, 1, 1, 3 * 95 * 10 * 5))
        self.assertEqual(self.totals(as_of=13, known=13), totals(13, 1, 1, 0, 1425))
        for known in (14, 15):
            self.assertEqual(self.listed(as_of=14, known=known),
                             [xrow("d1", "1.0.0", 3, 10, accepted_until=20)],
                             f"known {known}: accepted, so not overdue; not flagged")
            self.assertEqual(self.totals(as_of=14, known=known), totals(14, 1, 0, 0, 0))
        self.assertEqual(self.listed(as_of=14, known=16),
                         [xrow("d1", "1.0.0", 3, 10, exploited=True, accepted_until=20)])
        self.assertEqual(self.totals(as_of=14, known=16), totals(14, 1, 0, 1, 0))
        self.refused(query("/exposures", OPS, as_of=14, known=13), "known below as_of")

    def test_s4_27_known_with_the_other_parameters_and_callers(self):
        self.timeline_v()
        self.assertEqual(self.listed(as_of=5, known=16), self.listed(as_of=5),
                         "known at the highest day is everything")
        self.assertEqual(self.totals(as_of=13, known=16), self.totals(as_of=13))
        self.assertEqual(self.listed(T1, as_of=6, known=11), [D1_ROW], "team t1 sees its own")
        self.assertEqual(self.listed(T2, as_of=6, known=11), [], "team t2 has none that day")
        self.assertEqual(self.listed(as_of=6, known=11, deployment_id="d1"), [D1_ROW])
        self.assertEqual(self.listed(as_of=6, known=11, deployment_id="d2"), [])
        self.error(query("/exposures", T2, as_of=6, known=11, deployment_id="d1"), 404,
                   "not_found", "another team's deployment")
        got = self.ok(query("/exposures", OPS, as_of=6, known=11, limit=1), 200, "limit 1")
        self.assertEqual(got.json, {"exposures": [D1_ROW], "has_more": False})
        got = self.ok(query("/exposures", OPS, as_of=6, known=11, after="d1/A1"), 200, "after")
        self.assertEqual(got.json, {"exposures": [], "has_more": False})
        self.error(flag("A1", 40), 409, "already_exploited", "a refusal on day 40")
        self.error(scan("d1", 40, [("wren", "libz", "9.9.9")]), 409, "unknown_release")
        self.day_is(16, "a refusal does not raise the highest day")
        self.refused(query("/exposures", OPS, as_of=6, known=17), "known above the highest day")
        self.refused(query("/summary", OPS, as_of=6, known=40), "known above the highest day")
        self.assertEqual(self.listed(as_of=6, known=11), [D1_ROW], "and nothing has changed")
