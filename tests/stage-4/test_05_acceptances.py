"""Stage 4, "Accepted risk": RULES.md S4-28 to S4-33.

Fleet G (d1: team t1, criticality 3; d2: team t2, criticality 5; d3: team t1). Timeline Y:
libz 1.0.0, 1.1.0, 1.2.0 on day 0; scans of d1 and d2 [libz 1.0.0] on day 1; A1 (libz below
1.1.0, severity 75) on day 3, so (d1,A1) and (d2,A1) open on day 3 with fix_by 33.
"""
from __future__ import annotations

from api import (Case, FEED, OPS, SCANNER, T1, T2, a1, accept, acceptance, flag, new_key, post,
                 release, totals, xrow)

GOOD = {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 12}


def without(field) -> dict:
    return {name: value for name, value in GOOD.items() if name != field}


class Acceptances(Case):
    def setUp(self):
        super().setUp()
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")

    def until(self, deployment_id="d1", **params):
        return self.row(deployment_id, "A1", **params)["accepted_until"]

    def test_s4_28_a_team_accepts_for_its_own_deployments_and_ops_for_any(self):
        got = self.ok(accept("d1", "A1", 40, 12, token=T1), 201, "team t1 for d1")
        self.assertEqual(got.json, acceptance("d1", "A1", 12, 40), "from is the request's day")
        self.day_is(12, "an acceptance raises the highest day")
        got = self.ok(accept("d2", "A1", 30, 12, token=OPS), 201, "ops for d2")
        self.assertEqual(got.json, acceptance("d2", "A1", 12, 30))
        got = self.ok(accept("d2", "A1", 31, 13, token=T2), 201, "team t2 for d2")
        self.assertEqual(got.json, acceptance("d2", "A1", 13, 31))
        for token in (FEED, SCANNER):
            self.error(accept("d1", "A1", 40, 13, token=token), 403, "forbidden", token)
            self.error(post("/acceptances", token, {"day": "x"}), 403, "forbidden",
                       "the caller before the body")
        self.error(accept("d1", "A1", 40, 13, token=None), 401, "unauthenticated")
        self.assertEqual(self.listed(),
                         [xrow("d1", "1.0.0", 3, 33, accepted_until=40),
                          xrow("d2", "1.0.0", 3, 33, accepted_until=31)])
        self.day_is(13)

    def test_s4_29_until_is_a_day_at_least_day(self):
        self.refused(accept("d1", "A1", 11, 12, token=T1), "until 11 on day 12")
        for until in ("40", -1, 1.5, None, True, [40]):
            with self.subTest(until=until):
                self.refused(accept("d1", "A1", until, 12, token=T1), f"until {until!r}")
        for day in ("12", -1, 12.5, None):
            with self.subTest(day=day):
                self.refused(accept("d1", "A1", 40, day, token=T1), f"day {day!r}")
        for field in GOOD:
            with self.subTest(missing=field):
                self.refused(post("/acceptances", T1, without(field)), f"no {field}")
        for field, value in (("deployment_id", "d" * 65), ("deployment_id", ""),
                             ("deployment_id", 1), ("deployment_id", None),
                             ("advisory_id", "A" * 65), ("advisory_id", ""),
                             ("advisory_id", 1), ("advisory_id", "A 1")):
            with self.subTest(field=field, value=value):
                self.refused(post("/acceptances", T1, dict(GOOD, **{field: value})),
                             f"{field} {value!r}")
        self.refused(accept("d1", "A1", 40, 12, token=T1, **{"from": 12}), "a field `from`")
        self.refused(accept("d1", "A1", 40, 12, token=T1, note="x"), "an unknown field")
        self.refused(post("/acceptances", T1, [GOOD]), "a body that is not an object")
        self.refused(post("/acceptances", T1, raw=b'{"deployment_id": "d1",'), "broken JSON")
        self.refused(accept("d1", "A1", 40, 12, token=T1, key=None), "no Idempotency-Key")
        self.assertIsNone(self.until("d1"), "a refused acceptance accepts nothing")
        self.day_is(3)
        got = self.ok(accept("d1", "A1", 12, 12, token=T1), 201, "until equal to day")
        self.assertEqual(got.json, acceptance("d1", "A1", 12, 12))
        self.assertEqual(self.until("d1"), 12)
        self.assertIsNone(self.until("d2"), "only the accepted deployment")

    def test_s4_30_not_found_and_not_exposed(self):
        self.error(accept("nope", "A1", 40, 12), 404, "not_found", "an unknown deployment")
        self.error(accept("d2", "A1", 40, 12, token=T1), 404, "not_found",
                   "another team's deployment")
        self.error(accept("nope", "nope", 40, 12), 404, "not_found",
                   "the deployment before the advisory")
        self.error(accept("d2", "nope", 40, 12, token=T1), 404, "not_found",
                   "another team's deployment, unknown advisory")
        self.error(accept("d1", "nope", 40, 12, token=T1), 409, "not_exposed",
                   "an unknown advisory")
        self.error(accept("d3", "A1", 40, 12, token=T1), 409, "not_exposed",
                   "d3 runs nothing")
        self.error(accept("d3", "A1", 40, 12), 409, "not_exposed", "ops as well")
        self.day_is(3, "a refusal does not raise the highest day")
        self.assertIsNone(self.until("d1"))
        self.runs("d1", 13, ("libz", "1.1.0"))
        self.error(accept("d1", "A1", 40, 13, token=T1), 409, "not_exposed",
                   "the exposure is closed: no open exposure")
        self.ok(accept("d2", "A1", 40, 13, token=T2), 201, "d2 is still exposed")
        self.assertEqual(self.listed(), [xrow("d2", "1.0.0", 3, 33, accepted_until=40)])

    def test_s4_31_an_acceptance_is_idempotent(self):
        kc = new_key()
        first = self.ok(accept("d1", "A1", 40, 12, token=T1, key=kc), 201, "under kc")
        self.runs("d1", 13, ("libz", "1.1.0"))
        again = self.ok(accept("d1", "A1", 40, 12, token=T1, key=kc), 201,
                        "again under kc: the first answer, not stale_time or not_exposed")
        self.assertEqual(again.raw, first.raw)
        self.error(accept("d1", "A1", 41, 12, token=T1, key=kc), 409, "idempotency_key_reuse",
                   "kc with another body")
        kx = new_key()
        self.ok(accept("d2", "A1", 30, 13, token=OPS, key=kx), 201, "ops under kx")
        got = self.ok(accept("d2", "A1", 31, 13, token=T2, key=kx), 201,
                      "team t2 under the same text: keys are scoped to the caller")
        self.assertEqual(got.json, acceptance("d2", "A1", 13, 31))
        kn = new_key()
        refusal = self.error(accept("d3", "A1", 40, 13, token=T1, key=kn), 409, "not_exposed",
                             "d3 runs nothing")
        self.runs("d3", 13, ("libz", "1.0.0"))
        again = self.error(accept("d3", "A1", 40, 13, token=T1, key=kn), 409, "not_exposed",
                           "a first answer that was a refusal is repeated")
        self.assertEqual(again.raw, refusal.raw)
        self.assertIsNone(self.until("d3"))
        self.refused(accept("d2", "A1", 5, 11), "the body before stale_time")
        self.error(accept("d2", "A1", 40, 11), 409, "stale_time", "day 11 after day 13")
        # reading R4-c: as for a freeze, stale_time comes before the deployment is looked up
        self.error(accept("nope", "A1", 40, 11), 409, "stale_time",
                   "stale_time before 404 for the deployment in the body")
        self.assertEqual(self.until("d2"), 31)
        self.day_is(13)

    def test_s4_32_accepted_until_is_the_highest_until_covering_the_day_read(self):
        self.assertEqual(self.listed(deployment_id="d1"), [xrow("d1", "1.0.0", 3, 33)],
                         "accepted_until is null when nothing is accepted")
        self.ok(accept("d1", "A1", 14, 12), 201, "until 14, on day 12")
        self.assertEqual(self.listed(deployment_id="d1"),
                         [xrow("d1", "1.0.0", 3, 33, accepted_until=14)])
        got = self.ok(accept("d1", "A1", 13, 12), 201, "a second one, until 13, on day 12")
        self.assertEqual(got.json, acceptance("d1", "A1", 12, 13))
        self.assertEqual(self.until(), 14, "the highest until, not the latest")
        self.ok(accept("d1", "A1", 20, 13), 201, "until 20, on day 13")
        self.assertEqual(self.until(), 20)
        self.assertIsNone(self.until(as_of=11), "day 11: before the first acceptance")
        self.assertEqual(self.until(as_of=12), 14, "day 12: the one of day 13 does not cover it")
        self.assertEqual(self.until(as_of=13), 20)
        self.assertEqual(self.until(as_of=12, known=12), 14)
        self.assertIsNone(self.until("d2"), "d2 was never accepted")
        self.ok(release("wren", "libz", "1.3.0", 20), 201, "day 20")
        self.assertEqual(self.until(), 20, "the day `until` is still accepted")
        self.assertEqual(self.until(as_of=14), 20, "day 14: covered by 12..14 and 13..20")
        self.ok(release("wren", "libz", "1.4.0", 21), 201, "day 21")
        self.assertIsNone(self.until(), "day 21: no acceptance covers it")
        self.assertEqual(self.until(as_of=20), 20)
        self.assertIsNone(self.until(as_of=21))
        self.assertEqual(self.until(as_of=15), 20, "day 15: only 13..20 covers it")

    def test_s4_33_an_accepted_exposure_is_not_overdue_and_weighs_nothing(self):
        self.assertEqual(self.totals(), totals(3, 2, 0, 0, 225 + 375))
        self.ok(accept("d1", "A1", 40, 12, token=T1), 201, "d1 accepted from 12 to 40")
        self.assertEqual(self.totals(), totals(12, 2, 0, 0, 375), "d1 weighs 0, still open")
        self.assertEqual(self.totals(as_of=11), totals(11, 2, 0, 0, 600), "day 11: not accepted")
        self.ok(flag("A1", 34), 200, "flag on day 34")
        self.assertEqual(self.listed(),
                         [xrow("d1", "1.0.0", 3, 33, exploited=True, accepted_until=40),
                          xrow("d2", "1.0.0", 3, 33, exploited=True, overdue=True)],
                         "day 34 is past fix_by 33: d2 is overdue, the accepted d1 is not")
        self.assertEqual(self.totals(), totals(34, 2, 1, 2, 5 * 75 * 10 * 5))
        self.assertEqual(self.totals(as_of=33), totals(33, 2, 0, 0, 375))
        self.ok(release("wren", "libz", "1.3.0", 41), 201, "day 41")
        self.assertEqual(self.listed(),
                         [xrow("d1", "1.0.0", 3, 33, exploited=True, overdue=True),
                          xrow("d2", "1.0.0", 3, 33, exploited=True, overdue=True)],
                         "day 41: the acceptance is over")
        self.assertEqual(self.totals(), totals(41, 2, 2, 2, 11250 + 18750))
        self.assertEqual(self.totals(as_of=40), totals(40, 2, 1, 2, 18750), "day 40: accepted")
        self.assertEqual(self.listed(as_of=40),
                         [xrow("d1", "1.0.0", 3, 33, exploited=True, accepted_until=40),
                          xrow("d2", "1.0.0", 3, 33, exploited=True, overdue=True)])
