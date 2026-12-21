"""Stage 4 group 3: `known` with `as_of`, a day as the service knew it at the end of a later day."""
import unittest

from test_s2_group2 import OPS
from test_s4_group2 import Moments, P


class Known(Moments):
    """A1 on libz, [1.0.0, 1.2.0), severity 75, published on day 3."""

    def then(self, day, known, dep="d1"):
        got = self.s.call("GET", "/exposures?deployment_id=%s&as_of=%d&known=%d" % (dep, day, known), token=OPS)
        self.assertEqual(got[0], 200, got)
        return {e["advisory_id"]: e for e in got[1]["exposures"]}

    def summary(self, day, known=None):
        path = "/summary?as_of=%d" % day + ("" if known is None else "&known=%d" % known)
        got = self.s.call("GET", path, token=OPS)
        self.assertEqual(got[0], 200, got)
        return got[1]

    def test_a_day_from_as_of_to_the_highest_accepted_day(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(20)
        for path in ("/exposures", "/summary"):
            for query, status in (("as_of=10&known=10", 200), ("as_of=10&known=20", 200), ("as_of=20&known=20", 200),
                                  ("as_of=10&known=9", 422), ("as_of=10&known=21", 422), ("known=10", 422),
                                  ("known=20", 422), ("as_of=10&known=x", 422), ("as_of=10&known=", 422),
                                  ("as_of=10&known=12.0", 422), ("as_of=10&known=-1", 422), ("as_of=21&known=21", 422),
                                  ("as_of=10&known=12&known=13", 422)):
                got = self.s.call("GET", path + "?" + query, token=OPS)
                self.assertEqual(got[0], status, (path, query, got))
        got = self.s.call("GET", "/exposures?limit=0&known=10", token=OPS)   # limit comes first, as before
        self.assertEqual(got[0], 422)
        self.assertEqual(self.s.call("GET", "/exposures?as_of=10&known=9&ecosystem=nope", token=OPS)[0], 422)

    def test_a_late_scan_accepted_afterwards_is_not_known(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(12)
        self.assertEqual(self.late("d1", 7, (P, "libz", "1.3.0"))[0], 200)
        self.assertEqual(self.on(8), {})                           # as known now
        got = self.then(8, 11)["A1"]                               # at the end of day 11 no day 12 was accepted
        self.assertEqual((got["opened_day"], got["version"], got["fix_by"]), (4, "1.0.0", 34))
        self.assertEqual(self.then(8, 12), {})                     # nothing above day 12 was accepted yet
        self.tick(13)
        self.assertEqual(self.then(8, 12), {})                     # the late scan came before day 13
        self.assertEqual(self.then(8, 11)["A1"]["opened_day"], 4)
        self.assertEqual(self.then(6, 11), self.on(6))             # before the late scan's day nothing differs
        self.assertEqual((self.summary(8, 11)["open_exposures"], self.summary(8)["open_exposures"]), (1, 0))
        self.assertEqual(self.summary(8, 11)["open_exposures"], 1)

    def test_an_exposure_a_late_scan_opened_is_not_known(self):
        self.scan("d1", 4, (P, "libz", "1.2.0"))
        self.advisory("A2", P, "libz", [("1.1.0", "1.3.0")], severity=95, day=5)
        self.tick(12)
        self.late("d1", 6, (P, "libz", "1.0.0"))
        self.assertEqual({k: v["opened_day"] for k, v in self.on(8).items()}, {"A1": 6})
        self.assertEqual({k: v["opened_day"] for k, v in self.then(8, 11).items()}, {"A2": 5})
        self.assertEqual(self.then(8, 11)["A2"]["version"], "1.2.0")
        self.assertEqual((self.summary(8, 11)["open_exposures"], self.summary(8)["open_exposures"]), (1, 1))
        self.assertNotEqual(self.summary(8, 11)["risk"], self.summary(8)["risk"])

    def test_scans_between_stay_and_the_order_of_acceptance_counts(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.scan("d1", 10, (P, "libz", "1.2.0"))
        self.tick(12)
        self.late("d1", 7, (P, "libz", "1.3.0"))    # accepted before day 13
        self.tick(13)
        self.late("d1", 8, (P, "libz", "1.1.0"))    # accepted after it
        self.assertEqual(self.on(9)["A1"]["opened_day"], 8)
        self.assertEqual(self.then(9, 13)["A1"]["opened_day"], 8)
        self.assertEqual(self.then(9, 12), {})                      # the scan of day 7 was known, the one of day 8 not
        self.assertEqual(self.then(9, 11)["A1"]["opened_day"], 4)   # neither was
        self.assertEqual(self.then(7, 11)["A1"]["version"], "1.0.0")
        self.assertEqual(self.then(10, 11), {})                     # the scan of day 10 closed it either way
        self.assertEqual(self.then(10, 12), {})

    def test_a_flag_with_since_is_not_known_before_it_came(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(26)
        self.flag(30, since=24)
        self.assertTrue(self.on(25)["A1"]["exploited"])
        self.assertFalse(self.then(25, 29)["A1"]["exploited"])
        self.assertTrue(self.then(25, 30)["A1"]["exploited"])
        self.assertFalse(self.then(23, 30)["A1"]["exploited"])
        now, was = self.summary(25), self.summary(25, 29)
        self.assertEqual((now["exploited_open"], was["exploited_open"], now["risk"]), (1, 0, was["risk"] * 10))
        self.assertEqual(self.summary(25), now)   # the figures as known now are not replaced by the others

    def test_what_came_with_a_later_day_changes_nothing_on_the_day_read(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(9)
        before = self.on(8)
        self.amend(12, severity=95)
        self.s.post("/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 20, "day": 12}, token=OPS)
        for known in (8, 11, 12):
            self.assertEqual(self.then(8, known), before, known)
        self.assertEqual(before["A1"]["accepted_until"], None)

    def test_it_is_still_known_after_a_restart_and_an_import(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(12)
        self.late("d1", 7, (P, "libz", "1.3.0"))
        self.tick(26)
        self.flag(30, since=24)
        want = (self.then(8, 11), self.then(8, 12), self.then(25, 29), self.summary(8, 11), self.summary(25, 29))
        self.s.restart()
        self.assertEqual((self.then(8, 11), self.then(8, 12), self.then(25, 29), self.summary(8, 11), self.summary(25, 29)), want)
        doc = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204)
        self.assertEqual((self.then(8, 11), self.then(8, 12), self.then(25, 29), self.summary(8, 11), self.summary(25, 29)), want)
        self.assertEqual(self.then(8, 11)["A1"]["opened_day"], 4)


if __name__ == "__main__":
    unittest.main()
