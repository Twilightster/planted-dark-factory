"""Ruling R2-e: an accepted yank or freeze raises the highest accepted day (§3), and the kept summary follows it."""
import unittest

from helpers import Running, code

OPS, FEED, SCAN = "tok-ops", "tok-feed", "tok-scan"


class DayMoves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        s = self.s
        self.assertEqual(s.reset()[0], 204)
        for version in ("1.0.0", "1.1.0"):
            self.assertEqual(s.post("/releases", {"ecosystem": "heron", "package": "liba", "version": version, "day": 0}, token=FEED)[0], 201)
        r = s.post("/advisories", {"advisory_id": "A1", "ecosystem": "heron", "package": "liba", "severity": 80, "likelihood": 10,
                                   "day": 0, "ranges": [{"introduced": None, "fixed": "1.1.0"}]}, token=FEED)
        self.assertEqual(r[0], 201)
        r = s.post("/deployments/d1/scans", {"day": 1, "packages": [{"ecosystem": "heron", "package": "liba", "version": "1.0.0"}]}, token=SCAN)
        self.assertEqual(r[0], 200)
        self.first = s.call("GET", "/summary", token=OPS)[1]                 # read once, so a kept summary exists
        self.assertEqual((self.first["day"], self.first["open_exposures"], self.first["overdue"]), (1, 1, 0))
        self.due = s.call("GET", "/exposures", token=OPS)[1]["exposures"][0]["fix_by"]

    def summary(self):
        return self.s.call("GET", "/summary", token=OPS)[1]

    def test_a_yank_moves_the_day_and_nothing_else(self):
        r = self.s.post("/yanks", {"ecosystem": "heron", "package": "liba", "version": "1.1.0", "day": 3}, token=FEED)
        self.assertEqual(r[0], 200, r)
        self.assertEqual(self.summary(), dict(self.first, day=3))
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS)[1]["exposures"][0]["overdue"], False)
        r = self.s.post("/yanks", {"ecosystem": "heron", "package": "liba", "version": "1.1.0", "day": 9}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_yanked"))             # refused: the day stays
        self.assertEqual(self.summary()["day"], 3)
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "liba", "version": "1.2.0", "day": 2}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))                 # day 3 is the highest accepted day now

    def test_a_freeze_moves_the_day_and_the_summary_follows_it_past_fix_by(self):
        r = self.s.post("/freezes", {"deployment_id": "d1", "from": 4, "until": 6, "day": 4}, token="tok-t1")
        self.assertEqual(r[0], 201, r)
        self.assertEqual(self.summary(), dict(self.first, day=4))
        late = self.due + 1
        r = self.s.post("/freezes", {"deployment_id": "d2", "from": late, "until": late, "day": late}, token=OPS)
        self.assertEqual(r[0], 201, r)
        after = self.summary()
        self.assertEqual((after["day"], after["open_exposures"], after["overdue"], after["exploited_open"]), (late, 1, 1, 0))
        self.assertEqual(after["risk"], 5 * self.first["risk"])               # the same exposure, now past its fix-by day
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS)[1]["exposures"][0]["overdue"], True)
        self.s.restart()
        self.assertEqual(self.summary(), after)


if __name__ == "__main__":
    unittest.main()
