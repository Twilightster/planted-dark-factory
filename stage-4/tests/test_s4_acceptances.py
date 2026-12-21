"""Stage 4 group 3, "Accepted risk": POST /acceptances, `accepted_until`, not overdue, weight 0, rule 4."""
import unittest

from helpers import code
from test_s2_group2 import OPS, T1, T2
from test_s4_group1 import P
from test_s4_group2 import Moments


class Accepting(Moments):
    """A1 on libz, [1.0.0, 1.2.0), severity 75, published on day 3; d1..d3 are t1's, d4 is t2's."""

    def setUp(self):
        super().setUp()
        self.scan("d1", 4, (P, "libz", "1.0.0"))   # open from day 4, fix_by 34

    def accept(self, day, until, dep="d1", adv="A1", token=OPS, key="auto"):
        body = {"deployment_id": dep, "advisory_id": adv, "until": until, "day": day}
        return self.s.post("/acceptances", body, token=token, key=key)

    def summary(self, as_of=None):
        return self.s.call("GET", "/summary" + ("" if as_of is None else "?as_of=%d" % as_of), token=OPS)[1]

    def test_the_answer_names_the_pair_and_its_days(self):
        got = self.accept(12, 40, token=T1)
        self.assertEqual(got, (201, {"acceptance": {"deployment_id": "d1", "advisory_id": "A1", "from": 12, "until": 40}}))
        self.assertEqual(self.accept(12, 12)[0], 201)   # until may be the day itself

    def test_until_is_a_day_at_least_day(self):
        for until in (11, -1, "40", 40.0, None, True):
            self.assertEqual(self.accept(12, until)[0], 422, until)
        body = {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 12}
        for bad in (dict(body, extra=1), {k: v for k, v in body.items() if k != "until"},
                    dict(body, deployment_id=7), dict(body, advisory_id=None), dict(body, day="12")):
            self.assertEqual(self.s.post("/acceptances", bad, token=OPS)[0], 422, bad)
        self.assertIsNone(self.open_of()["A1"]["accepted_until"])

    def test_who_and_which_deployment(self):
        self.assertEqual(self.accept(12, 40, token="tok-feed")[0], 403)
        self.assertEqual(self.accept(12, 40, token="tok-scan")[0], 403)
        self.assertEqual(self.accept(12, 40, token=T2)[0], 404)        # another team's
        self.assertEqual(self.accept(12, 40, dep="nope")[0], 404)
        self.assertEqual(self.accept(12, 40, dep="nope", adv="nope", token=T1)[0], 404)   # 404 before not_exposed

    def test_no_open_exposure(self):
        for dep, adv in (("d2", "A1"), ("d1", "nope")):
            got = self.accept(12, 40, dep=dep, adv=adv)
            self.assertEqual((got[0], code(got)), (409, "not_exposed"))
        self.scan("d1", 13, (P, "libz", "1.2.0"))   # closed
        self.assertEqual(code(self.accept(13, 40)), "not_exposed")

    def test_the_order_of_the_checks(self):
        self.tick(20)
        self.assertEqual(self.accept(19, 18, dep="nope")[0], 422)                     # the body first
        self.assertEqual(code(self.accept(19, 40, dep="nope")), "stale_time")        # then the day
        first = self.accept(20, 40, dep="nope", key="k-1")
        self.assertEqual(first[0], 404)
        self.assertEqual(self.accept(20, 40, dep="nope", key="k-1"), first)           # kept under the key
        self.assertEqual(code(self.accept(20, 41, dep="nope", key="k-1")), "idempotency_key_reuse")
        self.assertEqual(self.s.post("/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 20},
                                     token=OPS, key=None)[0], 422)                    # no key

    def test_a_repeat_is_the_same_answer_and_one_acceptance(self):
        first = self.accept(12, 40, key="k-a")
        self.scan("d1", 13, (P, "libz", "1.2.0"))
        self.assertEqual(self.accept(12, 40, key="k-a"), first)   # not 409 not_exposed, not stale

    def test_accepted_until_is_the_highest_until_covering_the_day_read(self):
        self.assertIsNone(self.open_of()["A1"]["accepted_until"])
        self.accept(12, 20)
        self.accept(12, 15)
        self.accept(14, 30)
        self.assertEqual(self.open_of()["A1"]["accepted_until"], 30)
        self.assertEqual([self.on(day)["A1"]["accepted_until"] for day in (11, 12, 13)], [None, 20, 20])
        self.tick(25)
        self.assertEqual(self.open_of()["A1"]["accepted_until"], 30)
        self.assertEqual([self.on(day)["A1"]["accepted_until"] for day in (14, 20, 21)], [30, 30, 30])
        self.tick(31)
        self.assertIsNone(self.open_of()["A1"]["accepted_until"])
        self.assertEqual(self.on(30)["A1"]["accepted_until"], 30)

    def test_accepted_is_not_overdue_and_weighs_nothing(self):
        self.tick(40)   # fix_by 34: overdue, weight 5 * 75 * 5
        self.assertEqual((self.open_of()["A1"]["overdue"], self.summary()["overdue"], self.summary()["risk"]), (True, 1, 1875))
        self.accept(40, 44)
        got = self.open_of()["A1"]
        self.assertEqual((got["overdue"], got["accepted_until"], got["fix_by"], got["opened_day"]), (False, 44, 34, 4))
        now = self.summary()
        self.assertEqual((now["open_exposures"], now["overdue"], now["risk"]), (1, 0, 0))
        self.tick(45)   # the acceptance has run out
        self.assertEqual((self.open_of()["A1"]["overdue"], self.summary()["risk"]), (True, 1875))
        then = self.summary(as_of=42)
        self.assertEqual((then["open_exposures"], then["overdue"], then["risk"]), (1, 0, 0))
        self.assertEqual((self.on(42)["A1"]["overdue"], self.on(39)["A1"]["overdue"]), (False, True))
        self.assertEqual(self.summary(as_of=39)["risk"], 1875)

    def test_it_covers_a_later_exposure_of_the_same_pair(self):
        self.accept(12, 40)
        self.scan("d1", 13, (P, "libz", "1.2.0"))
        self.scan("d1", 15, (P, "libz", "1.1.0"))
        got = self.open_of()["A1"]
        self.assertEqual((got["opened_day"], got["accepted_until"]), (15, 40))

    def test_a_plan_leaves_an_accepted_exposure_off(self):
        self.scan("d2", 4, (P, "libz", "1.1.0"))
        self.accept(12, 12)
        for policy, day in (("baseline", 12), (None, 13)):
            got = self.plan(day, 5, policy)
            self.assertEqual(sorted(u[0] for u in got), ["d2"] if day == 12 else ["d1", "d2"], policy)

    def test_the_default_policy_leaves_it_off_too(self):
        self.accept(12, 20)
        self.assertEqual(self.plan(12, 5), [])
        self.assertEqual(self.plan(13, 5, "baseline"), [])

    def test_it_is_all_there_after_a_restart_and_an_import(self):
        self.accept(12, 20)
        self.tick(14)
        before = (self.open_of(), self.on(12), self.summary(), self.summary(as_of=13))
        self.s.restart()
        self.assertEqual((self.open_of(), self.on(12), self.summary(), self.summary(as_of=13)), before)
        doc = self.s.call("GET", "/_test/export")[1]
        self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204)
        self.assertEqual((self.open_of(), self.on(12), self.summary(), self.summary(as_of=13)), before)
        self.assertEqual(before[0]["A1"]["accepted_until"], 20)


if __name__ == "__main__":
    unittest.main()
