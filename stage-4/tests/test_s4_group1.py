"""Stage 4 group 1: amendments, withdrawal, `409 withdrawn`, the two new record fields, `since` on a flag."""
import unittest

from helpers import code
from test_s2_group2 import Base, FEED, OPS, SCAN, T1

P = "plain"


class Group1(Base):
    def setUp(self):
        super().setUp()
        self.release(P, "libz", "1.0.0", "1.1.0", "1.2.0", "1.3.0")
        self.advisory("A1", P, "libz", [("1.0.0", "1.2.0")], severity=75, day=3)

    def amend(self, day, key="auto", adv="A1", token=FEED, **fields):
        return self.s.post("/advisories/%s/amendments" % adv, dict(fields, day=day), token=token, key=key)

    def withdraw(self, day, key="auto", adv="A1", token=FEED):
        return self.s.post("/advisories/%s/withdrawal" % adv, {"day": day}, token=token, key=key)

    def flag(self, day, adv="A1", **fields):
        return self.s.post("/advisories/%s/exploited" % adv, dict(fields, day=day), token=FEED)

    def record(self, adv="A1"):
        return self.s.call("GET", "/advisories/" + adv, token=OPS)[1]["advisory"]

    def open_of(self, dep="d1"):
        got = self.s.call("GET", "/exposures?deployment_id=" + dep, token=OPS)[1]["exposures"]
        return {e["advisory_id"]: e for e in got}


class Amendments(Group1):
    def test_the_record_always_carries_both_days(self):
        got = self.record()
        self.assertIsNone(got["amended_day"])
        self.assertIsNone(got["withdrawn_day"])
        self.assertEqual(set(got) - {"ecosystem"}, {"advisory_id", "package", "ranges", "severity", "likelihood",
                                                    "published_day", "exploited_day", "amended_day", "withdrawn_day"})

    def test_an_amendment_gives_the_new_values(self):
        status, body = self.amend(12, ranges=[{"introduced": "1.0.0", "fixed": "1.3.0"}], severity=85)
        self.assertEqual(status, 200)
        adv = body["advisory"]
        self.assertEqual((adv["ranges"], adv["severity"], adv["amended_day"], adv["withdrawn_day"]),
                         ([{"introduced": "1.0.0", "fixed": "1.3.0"}], 85, 12, None))
        self.assertEqual(self.record(), adv)
        self.assertEqual(self.amend(15, severity=20)[1]["advisory"]["amended_day"], 15)   # the last amendment
        self.assertEqual(self.record()["ranges"], [{"introduced": "1.0.0", "fixed": "1.3.0"}])   # ranges kept

    def test_one_of_the_two_is_enough_and_none_is_422(self):
        self.assertEqual(self.amend(12, severity=10)[0], 200)
        self.assertEqual(self.amend(12, ranges=[{"introduced": None, "fixed": "1.1.0"}])[0], 200)
        self.assertEqual(code(self.amend(12)), "validation_failed")
        for bad in ({"severity": 101}, {"severity": -1}, {"severity": "85"}, {"severity": True}, {"severity": None},
                    {"ranges": []}, {"ranges": None}, {"ranges": [{"introduced": "1.2.0", "fixed": "1.0.0"}]},
                    {"ranges": [{"introduced": "1.0", "fixed": None}]}, {"ranges": [{"introduced": None}]},
                    {"ranges": [{"introduced": None, "fixed": None}] * 11}, {"severity": 5, "likelihood": 3},
                    {"severity": 5, "package": "libz"}):
            self.assertEqual(self.amend(12, **bad)[0], 422, bad)
        self.assertEqual(self.s.post("/advisories/A1/amendments", {"severity": 5}, token=FEED)[0], 422)   # no day
        self.assertEqual(self.record()["amended_day"], 12)

    def test_who_and_what(self):
        self.assertEqual(self.amend(12, severity=5, token=OPS)[0], 403)
        self.assertEqual(self.withdraw(12, token=T1)[0], 403)
        self.assertEqual(self.amend(12, severity=5, adv="nope")[0], 404)
        self.assertEqual(self.withdraw(12, adv="nope")[0], 404)
        self.assertEqual(self.amend(12, adv="nope")[0], 404)   # the id in the path comes before the body
        self.assertEqual(self.s.post("/advisories/A1/amendments", {"day": 12, "severity": 5}, token=FEED, key=None)[0], 422)
        self.assertEqual(code(self.amend(2, severity=5)), "stale_time")   # day 3 was accepted

    def test_new_ranges_open_and_close_from_that_day(self):
        self.scan("d1", 4, (P, "libz", "1.2.0"))
        self.scan("d2", 4, (P, "libz", "1.0.0"))
        self.assertEqual(self.open_of("d1"), {})
        self.assertEqual(self.open_of("d2")["A1"]["opened_day"], 4)
        self.amend(12, ranges=[{"introduced": "1.1.0", "fixed": "1.3.0"}])
        self.assertEqual(self.open_of("d1")["A1"]["opened_day"], 12)   # 1.2.0 is covered from day 12
        self.assertEqual(self.open_of("d2"), {})                       # 1.0.0 is not, from day 12

    def test_fix_by_follows_the_severity_and_the_opening_day_stays(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.assertEqual(self.open_of()["A1"]["fix_by"], 34)
        self.amend(12, severity=95)
        got = self.open_of()["A1"]
        self.assertEqual((got["opened_day"], got["fix_by"], got["overdue"]), (4, 11, True))
        self.amend(12, severity=10)
        self.assertEqual(self.open_of()["A1"]["fix_by"], 184)

    def test_a_repeated_key_changes_nothing_more(self):
        first = self.amend(12, key="am-1", severity=85)
        self.amend(14, severity=20)
        self.assertEqual(self.amend(12, key="am-1", severity=85), first)
        self.assertEqual((self.record()["severity"], self.record()["amended_day"]), (20, 14))
        self.assertEqual(code(self.amend(12, key="am-1", severity=86)), "idempotency_key_reuse")

    def test_it_is_still_there_after_a_restart(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.amend(12, ranges=[{"introduced": "1.1.0", "fixed": None}], severity=95)
        before = self.record()
        self.s.restart()
        self.assertEqual(self.record(), before)
        self.assertEqual(self.open_of(), {})
        self.scan("d1", 13, (P, "libz", "1.3.0"))
        self.assertEqual(self.open_of()["A1"]["fix_by"], 20)


class Withdrawals(Group1):
    def test_a_withdrawn_advisory_exposes_nothing(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        status, body = self.withdraw(14)
        self.assertEqual((status, body["advisory"]["withdrawn_day"], body["advisory"]["amended_day"]), (200, 14, None))
        self.assertEqual(body["advisory"]["ranges"], [{"introduced": "1.0.0", "fixed": "1.2.0"}])
        self.assertEqual(self.open_of(), {})
        self.scan("d2", 15, (P, "libz", "1.1.0"))   # a scan afterwards opens nothing
        self.assertEqual(self.open_of("d2"), {})
        self.assertEqual(self.s.call("GET", "/summary", token=OPS)[1]["open_exposures"], 0)
        self.assertEqual(self.plan(16, 5), [])

    def test_a_withdrawn_advisory_takes_no_further_change(self):
        self.withdraw(14)
        for got in (self.amend(15, severity=5), self.withdraw(15), self.flag(15), self.flag(15, since=14)):
            self.assertEqual((got[0], code(got)), (409, "withdrawn"))
        self.assertEqual(self.amend(15)[0], 422)            # the body comes before the state
        self.assertEqual(self.flag(15, since=16)[0], 422)
        self.assertEqual(self.withdraw(14, key="k-w")[0], 409)
        self.assertEqual(self.record()["withdrawn_day"], 14)

    def test_only_day_and_a_repeat(self):
        self.assertEqual(self.s.post("/advisories/A1/withdrawal", {"day": 14, "severity": 3}, token=FEED)[0], 422)
        self.assertEqual(self.s.post("/advisories/A1/withdrawal", {}, token=FEED)[0], 422)
        first = self.withdraw(14, key="w-1")
        self.assertEqual(first[0], 200)
        self.assertEqual(self.withdraw(14, key="w-1"), first)   # the same answer, not 409 withdrawn

    def test_it_is_still_withdrawn_after_a_restart_and_an_export(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.withdraw(14)
        self.s.restart()
        self.assertEqual(self.record()["withdrawn_day"], 14)
        doc = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204)
        self.scan("d1", 15, (P, "libz", "1.1.0"))
        self.assertEqual(self.open_of(), {})
        self.assertEqual(code(self.amend(15, severity=1)), "withdrawn")


class Since(Group1):
    def test_exploited_day_becomes_since(self):
        status, body = self.flag(30, since=24)
        self.assertEqual((status, body["advisory"]["exploited_day"]), (200, 24))
        self.assertEqual(self.record()["exploited_day"], 24)

    def test_without_it_the_flags_day(self):
        self.assertEqual(self.flag(30)[1]["advisory"]["exploited_day"], 30)

    def test_from_0_to_the_flags_day(self):
        for bad in (31, -1, "24", 24.0, None, True, [24]):
            self.assertEqual(self.flag(30, since=bad)[0], 422, bad)
        self.assertIsNone(self.record()["exploited_day"])
        self.assertEqual(self.flag(30, since=30)[0], 200)

    def test_before_the_publication(self):
        got = self.flag(30, since=2)   # published on day 3
        self.assertEqual((got[0], code(got)), (409, "before_publication"))
        self.assertIsNone(self.record()["exploited_day"])
        self.assertEqual(self.flag(30, since=3)[1]["advisory"]["exploited_day"], 3)

    def test_already_flagged_comes_first(self):
        self.flag(30)
        self.assertEqual(code(self.flag(31, since=2)), "already_exploited")

    def test_an_earlier_day_read_again_shows_it_exploited(self):
        self.scan("d1", 4, (P, "libz", "1.0.0"))
        self.s.post("/releases", {"package": "other", "version": "1.0.0", "day": 30}, token=FEED)
        then = self.s.call("GET", "/summary?as_of=25", token=OPS)[1]
        self.assertEqual(then["exploited_open"], 0)
        self.flag(30, since=24)
        again = self.s.call("GET", "/summary?as_of=25", token=OPS)[1]
        self.assertEqual((again["exploited_open"], again["risk"]), (1, then["risk"] * 10))
        self.assertEqual(self.s.call("GET", "/summary?as_of=23", token=OPS)[1]["exploited_open"], 0)


if __name__ == "__main__":
    unittest.main()
