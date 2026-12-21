"""Stage 4 group 2: moments, fix_by by the severity on the day read, late scans, the past as known now."""
import unittest

from helpers import code
from test_s2_group2 import FEED, OPS, SCAN
from test_s4_group1 import Group1, P


class Moments(Group1):
    """A1 on libz, [1.0.0, 1.2.0), severity 75, published on day 3 (Group1)."""

    def tick(self, day):
        """Any other request of that day: it raises the highest accepted day."""
        r = self.s.post("/releases", {"package": "tick", "version": "%d.0.0" % day, "day": day}, token=FEED)
        self.assertEqual(r[0], 201, r)

    def late(self, dep, day, *packages):
        entries = [{"ecosystem": e, "package": p, "version": v} for e, p, v in packages]
        return self.s.post("/deployments/%s/scans" % dep, {"day": day, "packages": entries}, token=SCAN)

    def on(self, day, dep="d1"):
        got = self.s.call("GET", "/exposures?deployment_id=%s&as_of=%d" % (dep, day), token=OPS)
        self.assertEqual(got[0], 200, got)
        return {e["advisory_id"]: e for e in got[1]["exposures"]}

    def dep(self, dep="d1", as_of=None):
        path = "/deployments/" + dep + ("" if as_of is None else "?as_of=%d" % as_of)
        return self.s.call("GET", path, token=OPS)[1]["deployment"]


class LateScans(Moments):
    def test_up_to_14_days_back_and_only_a_scan(self):
        self.tick(20)
        self.assertEqual(self.late("d1", 6, (P, "libz", "1.0.0"))[0], 200)
        got = self.late("d1", 5, (P, "libz", "1.0.0"))
        self.assertEqual((got[0], code(got)), (409, "stale_time"))
        other = self.s.post("/releases", {"package": "libq", "version": "1.0.0", "day": 19}, token=FEED)
        self.assertEqual(code(other), "stale_time")   # every other request keeps §3's rule
        self.assertEqual(code(self.amend(19, severity=5)), "stale_time")

    def test_it_changes_what_runs_only_until_the_later_scan(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.scan("d1", 10, (P, "libz", "1.2.0"))
        self.tick(12)
        self.assertEqual(self.on(8)["A1"]["opened_day"], 4)
        status, body = self.late("d1", 7, (P, "libz", "1.3.0"))
        self.assertEqual(status, 200)
        shown = body["deployment"]   # the deployment as it is now
        self.assertEqual((shown["packages"][0]["version"], shown["last_scan_day"]), ("1.2.0", 10))
        self.assertEqual(self.dep(), shown)
        self.assertEqual(self.dep(as_of=6)["packages"][0]["version"], "1.0.0")
        self.assertEqual(self.dep(as_of=8)["packages"][0]["version"], "1.3.0")
        self.assertEqual(self.dep(as_of=8)["last_scan_day"], 7)
        self.assertEqual(self.dep(as_of=10)["packages"][0]["version"], "1.2.0")
        self.assertEqual(self.on(6)["A1"]["opened_day"], 4)
        self.assertEqual(self.on(7), {})    # it stopped holding on day 7
        self.assertEqual(self.on(8), {})    # read before the late scan this day showed it open
        self.assertEqual(self.open_of(), {})

    def test_it_opens_an_exposure_for_the_days_between(self):
        self.scan("d1", 4, (P, "libz", "1.3.0"))
        self.scan("d1", 10, (P, "libz", "1.3.0"))
        self.tick(12)
        self.assertEqual(self.s.call("GET", "/summary?as_of=8", token=OPS)[1]["open_exposures"], 0)
        self.late("d1", 7, (P, "libz", "1.1.0"))
        got = self.on(8)["A1"]
        self.assertEqual((got["opened_day"], got["fix_by"], got["version"]), (7, 37, "1.1.0"))
        self.assertEqual(self.s.call("GET", "/summary?as_of=8", token=OPS)[1]["open_exposures"], 1)
        self.assertEqual(self.on(6), {})
        self.assertEqual(self.on(10), {})   # the later scan closed it on day 10
        self.assertEqual(self.open_of(), {})
        self.assertEqual(self.s.call("GET", "/summary", token=OPS)[1]["open_exposures"], 0)

    def test_with_no_later_scan_it_is_what_runs_now(self):
        self.scan("d1", 4, (P, "libz", "1.2.0"))
        self.tick(12)
        self.late("d1", 9, (P, "libz", "1.0.0"))
        got = self.open_of()["A1"]
        self.assertEqual((got["opened_day"], got["fix_by"], got["version"]), (9, 39, "1.0.0"))
        self.assertEqual(self.dep()["last_scan_day"], 9)
        self.assertEqual(self.on(8), {})
        self.assertEqual(self.on(9)["A1"]["opened_day"], 9)

    def test_the_same_version_keeps_the_exposure_and_its_opening_day(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.scan("d1", 10, (P, "libz", "1.0.0"))
        self.tick(12)
        self.late("d1", 7, (P, "libz", "1.1.0"))   # another covered version
        self.assertEqual(self.open_of()["A1"]["opened_day"], 4)
        self.assertEqual(self.on(8)["A1"]["version"], "1.1.0")

    def test_closed_and_holding_again_is_a_new_exposure(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(12)
        self.late("d1", 7, (P, "libz", "1.3.0"))
        self.assertEqual(self.open_of(), {})
        self.late("d1", 9, (P, "libz", "1.0.0"))
        self.assertEqual(self.open_of()["A1"]["opened_day"], 9)
        self.assertEqual(self.on(6)["A1"]["opened_day"], 4)
        self.assertEqual(self.on(8), {})

    def test_an_advisory_covers_nothing_before_its_publication(self):
        self.scan("d1", 4, (P, "libz", "1.3.0"))
        self.advisory("A2", P, "libz", [("1.1.0", "1.2.0")], severity=95, day=8)
        self.tick(12)
        self.late("d1", 6, (P, "libz", "1.1.0"))
        got = self.open_of()
        self.assertEqual((got["A1"]["opened_day"], got["A2"]["opened_day"], got["A2"]["fix_by"]), (6, 8, 15))
        self.assertEqual(sorted(self.on(7)), ["A1"])

    def test_what_an_advisory_said_then_counts(self):
        self.scan("d1", 4, (P, "libz", "1.3.0"))
        self.tick(6)
        self.amend(8, ranges=[{"introduced": "1.2.0", "fixed": "1.3.0"}])   # from day 8 it covers 1.2.0 only
        self.withdraw(11)
        self.tick(12)
        self.late("d1", 5, (P, "libz", "1.0.0"))
        self.assertEqual(self.on(7)["A1"]["opened_day"], 5)   # covered as published
        self.assertEqual(self.on(8), {})                      # not by the amended ranges
        self.late("d1", 9, (P, "libz", "1.2.0"))
        self.assertEqual(self.on(10)["A1"]["opened_day"], 9)
        self.assertEqual(self.on(11), {})                     # withdrawn on day 11
        self.assertEqual(self.open_of(), {})

    def test_it_is_all_there_after_a_restart(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.scan("d1", 10, (P, "libz", "1.2.0"))
        self.tick(12)
        self.late("d1", 7, (P, "libz", "1.3.0"))
        self.late("d1", 8, (P, "libz", "1.1.0"))
        before = [self.on(day) for day in range(3, 12)] + [self.dep(), self.dep(as_of=8)]
        self.s.restart()
        self.assertEqual([self.on(day) for day in range(3, 12)] + [self.dep(), self.dep(as_of=8)], before)
        self.assertEqual(before[5]["A1"]["opened_day"], 8)   # day 8: open again from the second late scan
        doc = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204)
        self.assertEqual([self.on(day) for day in range(3, 12)] + [self.dep(), self.dep(as_of=8)], before)


class SeverityOnTheDayRead(Moments):
    def test_a_past_day_keeps_the_severity_it_had(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.tick(10)
        then = self.s.call("GET", "/summary?as_of=9", token=OPS)[1]
        self.amend(12, severity=95)
        self.tick(13)
        got = self.on(9)["A1"]
        self.assertEqual((got["fix_by"], got["overdue"]), (34, False))
        self.assertEqual(self.s.call("GET", "/summary?as_of=9", token=OPS)[1], then)
        got = self.on(12)["A1"]   # from the amendment's day: 4 + 7
        self.assertEqual((got["opened_day"], got["fix_by"], got["overdue"]), (4, 11, True))
        now = self.s.call("GET", "/summary?as_of=12", token=OPS)[1]
        self.assertEqual((now["overdue"], now["risk"]), (1, then["risk"] // 75 * 95 * 5))

    def test_closed_by_a_withdrawal_is_not_shown_on_that_day(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.withdraw(14)
        self.tick(15)
        self.assertEqual(self.on(13)["A1"]["opened_day"], 4)
        self.assertEqual(self.on(14), {})


if __name__ == "__main__":
    unittest.main()
