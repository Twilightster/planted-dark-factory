"""Stage 4, "Exploits found late": RULES.md S4-12 to S4-15.

Fleet G; A1 is wren libz below 1.1.0, severity 75, published on day 3.
"""
from __future__ import annotations

from api import (Case, FEED, OPS, T1, a1, a1_record, flag, flag_since, new_key, post, release,
                 totals, xrow)

EXPLOITED = "/advisories/A1/exploited"


class Since(Case):
    def test_s4_12_exploited_day_becomes_since(self):
        for advisory_id in ("A1", "A2", "A3", "A4"):
            self.ok(a1(3, advisory_id), 201, advisory_id)
        got = self.ok(flag_since("A1", 30, 24), 200, "flag on day 30, since 24")
        self.assertEqual(got.json, {"advisory": a1_record(exploited_day=24)})
        self.assertEqual(self.advisory("A1"), a1_record(exploited_day=24))
        self.day_is(30, "the flag's day, not since, is the request's day")
        got = self.ok(flag("A2", 30), 200, "a flag without since")
        self.assertEqual(got.json, {"advisory": a1_record(advisory_id="A2", exploited_day=30)},
                         "without since: the flag's day, as in section 7")
        got = self.ok(flag_since("A3", 30, 30), 200, "since equal to the flag's day")
        self.assertEqual(got.json["advisory"]["exploited_day"], 30)
        got = self.ok(flag_since("A4", 30, 3), 200, "since equal to the published day")
        self.assertEqual(got.json["advisory"]["exploited_day"], 3)
        self.error(flag("A1", 31), 409, "already_exploited", "a second flag")
        self.error(flag_since("A1", 31, 5), 409, "already_exploited", "a second flag with since")
        self.assertEqual(self.advisory("A1"), a1_record(exploited_day=24))
        self.day_is(30)

    def test_s4_13_since_is_an_integer_from_0_to_the_flags_day(self):
        self.ok(a1(), 201, "A1")
        for since in (31, -1, "24", 24.5, True, None, [24], {}):
            with self.subTest(since=since):
                self.refused(flag_since("A1", 30, since), f"since {since!r} with day 30")
        self.refused(post(EXPLOITED, FEED, {"day": 30, "since": 2, "x": 1}),
                     "an unknown field: the body before the state")
        self.refused(post(EXPLOITED, FEED, {"since": 24}), "since without day")
        self.refused(flag_since("A1", 30, 24, key=None), "no Idempotency-Key")
        self.error(flag_since("A1", 30, 24, token=OPS), 403, "forbidden", "only the feed")
        self.error(flag_since("A1", 30, 31, token=T1), 403, "forbidden",
                   "the caller before the body")
        self.error(flag_since("nope", 30, 24), 404, "not_found", "an unknown advisory")
        self.error(flag_since("nope", 30, 31), 404, "not_found", "the path before the body")
        self.assertEqual(self.advisory(), a1_record(), "not flagged")
        self.day_is(3)
        self.ok(flag_since("A1", 30, 29), 200, "an integer in range")

    def test_s4_14_since_before_publication(self):
        self.ok(a1(), 201, "A1, published on day 3")
        key = new_key()
        first = self.error(flag_since("A1", 30, 2, key=key), 409, "before_publication",
                           "since 2, published on day 3")
        self.error(flag_since("A1", 30, 0), 409, "before_publication", "since 0")
        self.assertEqual(self.advisory(), a1_record(), "a refused flag changes nothing")
        self.day_is(3, "a 409 does not raise the highest day")
        again = self.error(flag_since("A1", 30, 2, key=key), 409, "before_publication",
                           "the refusal again under its key")
        self.assertEqual(again.raw, first.raw)
        self.refused(flag_since("A1", 30, 31), "422 for the body before the state")
        self.ok(release("wren", "libz", "1.0.0", 10), 201, "a release on day 10")
        self.error(flag_since("A1", 5, 2), 409, "stale_time", "stale_time before the state")
        got = self.ok(flag_since("A1", 30, 3), 200, "since on the published day")
        self.assertEqual(got.json, {"advisory": a1_record(exploited_day=3)})
        self.error(flag_since("A1", 30, 5), 409, "already_exploited",
                   "it is exploited now; a second flag with a good since")

    def test_s4_15_since_reaches_into_the_past(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.ok(flag_since("A1", 30, 24), 200, "flag on day 30, since 24")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33, exploited=True)])
        self.assertEqual(self.totals(), totals(30, 1, 0, 1, 2250))
        self.assertEqual(self.listed(as_of=23), [xrow("d1", "1.0.0", 3, 33)],
                         "day 23: not yet exploited")
        self.assertEqual(self.listed(as_of=24), [xrow("d1", "1.0.0", 3, 33, exploited=True)],
                         "day 24: exploited since then")
        self.assertEqual(self.totals(as_of=23), totals(23, 1, 0, 0, 225))
        self.assertEqual(self.totals(as_of=24), totals(24, 1, 0, 1, 2250))
        self.assertEqual(self.totals(as_of=24, known=29), totals(24, 1, 0, 0, 225),
                         "at the end of day 29 the flag was not known")
        self.assertEqual(self.listed(as_of=24, known=29), [xrow("d1", "1.0.0", 3, 33)])
        self.assertEqual(self.listed(as_of=24, known=30),
                         [xrow("d1", "1.0.0", 3, 33, exploited=True)])
        self.assertEqual(self.totals(as_of=30, known=30), totals(30, 1, 0, 1, 2250))
