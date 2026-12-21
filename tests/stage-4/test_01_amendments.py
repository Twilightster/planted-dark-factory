"""Stage 4, "Amendments and withdrawals": RULES.md S4-01 to S4-11.

Fleet G; every package is wren libz; A1 is libz below 1.1.0, severity 75, likelihood 120,
published on day 3. Every expected value is worked out in RULES.md from the text alone.
"""
from __future__ import annotations

from api import (Case, FEED, OPS, SCANNER, T1, T2, a1, a1_record, accept, amend, flag,
                 flag_since, get, new_key, post, release, rng, totals, withdraw, xrow)

AMENDMENTS = "/advisories/A1/amendments"
WITHDRAWAL = "/advisories/A1/withdrawal"


class Amendments(Case):
    def test_s4_01_an_amendment_gives_the_advisory_its_new_values(self):
        self.ok(a1(), 201, "A1")
        got = self.ok(amend("A1", 12, ranges=[rng("1.0.0", "1.3.0")], severity=85), 200,
                      "amendment of ranges and severity on day 12")
        want = a1_record(ranges=[rng("1.0.0", "1.3.0")], severity=85, amended_day=12)
        self.assertEqual(got.json, {"advisory": want})
        self.assertEqual(self.advisory(), want, "GET /advisories/A1 after the amendment")
        self.day_is(12, "an accepted amendment raises the highest day")

    def test_s4_02_day_and_at_least_one_of_ranges_and_severity(self):
        self.ok(a1(), 201, "A1")
        got = self.ok(amend("A1", 12, severity=85), 200, "severity alone")
        self.assertEqual(got.json, {"advisory": a1_record(severity=85, amended_day=12)},
                         "the ranges stay")
        got = self.ok(amend("A1", 13, ranges=[rng(None, "1.2.0")]), 200, "ranges alone")
        after = a1_record(severity=85, ranges=[rng(None, "1.2.0")], amended_day=13)
        self.assertEqual(got.json, {"advisory": after}, "the severity stays")
        self.refused(amend("A1", 14), "day alone")
        self.refused(post(AMENDMENTS, FEED, {"severity": 85}), "no day")
        self.refused(amend("A1", 14, severity=85, likelihood=5),
                     "likelihood is not named for an amendment")
        self.refused(amend("A1", 14, severity=85, note="x"), "an unknown field")
        self.refused(post(AMENDMENTS, FEED, [14]), "a body that is not an object")
        self.refused(post(AMENDMENTS, FEED, raw=b'{"day": 14, "severity": 85'), "broken JSON")
        self.assertEqual(self.advisory(), after, "a refused amendment changes nothing")
        self.day_is(13, "a refused amendment does not raise the highest day")

    def test_s4_03_ranges_and_severity_as_in_section_7(self):
        self.ok(a1(), 201, "A1")
        eleven = [rng(f"{n}.0.0", f"{n}.5.0") for n in range(1, 12)]
        bad_ranges = {
            "no range": [],
            "eleven ranges": eleven,
            "null": None,
            "an object": {},
            "text": "1.0.0",
            "introduced newer than fixed": [rng("1.2.0", "1.1.0")],
            "introduced equal to fixed": [rng("1.1.0", "1.1.0")],
            "a third field in a range": [{"introduced": None, "fixed": "1.1.0", "x": 1}],
            "a range without fixed": [{"introduced": "1.0.0"}],
            "a bound that is not a wren version": [rng("1.0", None)],
            "a bound that is a number": [rng(None, 2)],
            "a range that is not an object": ["1.0.0"],
        }
        for why, ranges in bad_ranges.items():
            with self.subTest(ranges=why):
                self.refused(amend("A1", 12, ranges=ranges), f"ranges: {why}")
        for severity in (101, -1, "85", 8.5, True, None, [85]):
            with self.subTest(severity=severity):
                self.refused(amend("A1", 12, severity=severity), f"severity {severity!r}")
        for day in (-1, "12", 12.5, None, True):
            with self.subTest(day=day):
                self.refused(amend("A1", day, severity=85), f"day {day!r}")
        self.refused(amend("A1", 12, severity=85, ranges=[]), "a good severity with bad ranges")
        self.assertEqual(self.advisory(), a1_record(), "nothing was amended")
        self.day_is(3)
        self.ok(amend("A1", 12, ranges=eleven[:10]), 200, "ten ranges")
        self.ok(amend("A1", 12, severity=0), 200, "severity 0")
        got = self.ok(amend("A1", 12, severity=100), 200, "severity 100")
        self.assertEqual(got.json, {"advisory": a1_record(ranges=eleven[:10], severity=100,
                                                          amended_day=12)})

    def test_s4_04_callers_then_the_path_then_the_body_then_the_day(self):
        self.ok(a1(), 201, "A1")
        good, broken = {"day": 12, "severity": 85}, {"day": 12}
        for path, fine in ((AMENDMENTS, good), (WITHDRAWAL, {"day": 12})):
            for token in (OPS, SCANNER, T1):
                with self.subTest(path=path, token=token):
                    self.error(post(path, token, fine), 403, "forbidden", "only the feed")
                    self.error(post(path, token, {"day": "x"}), 403, "forbidden",
                               "the caller before the body")
            self.error(post(path, None, fine), 401, "unauthenticated", f"{path} without a token")
            self.error(post(path, "nobody", fine), 401, "unauthenticated", "an unknown token")
        for path in ("/advisories/nope/amendments", "/advisories/nope/withdrawal"):
            self.error(post(path, FEED, good if "amend" in path else {"day": 12}), 404,
                       "not_found", f"{path}: an unknown advisory")
            self.error(post(path, FEED, {"day": "x"}), 404, "not_found",
                       "the id in the path before the body")
            self.error(post(path, T1, {"day": 12}), 403, "forbidden",
                       "the caller before the id in the path")
        self.refused(post(AMENDMENTS, FEED, broken), "the body")
        self.error(amend("A1", 2, severity=85), 409, "stale_time", "day 2 after day 3")
        self.error(withdraw("A1", 2), 409, "stale_time", "a withdrawal on day 2 after day 3")
        self.refused(amend("A1", 2), "the body before stale_time")
        self.assertEqual(self.advisory(), a1_record(), "nothing changed")
        self.day_is(3)

    def test_s4_05_both_take_an_idempotency_key(self):
        self.ok(a1(), 201, "A1")
        ka, kw = new_key(), new_key()
        first = self.ok(amend("A1", 12, severity=85, key=ka), 200, "amendment under ka")
        self.ok(amend("A1", 13, severity=20), 200, "a second amendment on day 13")
        again = self.ok(amend("A1", 12, severity=85, key=ka), 200,
                        "the first amendment again: a repeat, before stale_time")
        self.assertEqual(again.raw, first.raw, "the first answer, exactly")
        self.assertEqual(again.json, {"advisory": a1_record(severity=85, amended_day=12)})
        self.assertEqual(self.advisory(), a1_record(severity=20, amended_day=13),
                         "a repeat changes nothing")
        self.error(amend("A1", 12, severity=86, key=ka), 409, "idempotency_key_reuse",
                   "ka with another body")
        self.error(withdraw("A1", 14, key=ka), 409, "idempotency_key_reuse",
                   "ka on another path")
        self.refused(amend("A1", 14, severity=30, key=None), "an amendment without a key")
        self.refused(withdraw("A1", 14, key=None), "a withdrawal without a key")
        self.refused(amend("A1", 14, severity=30, key="k" * 201), "a key of 201 characters")
        self.assertEqual(self.advisory(), a1_record(severity=20, amended_day=13))
        gone = self.ok(withdraw("A1", 14, key=kw), 200, "withdrawal under kw")
        again = self.ok(withdraw("A1", 14, key=kw), 200,
                        "the withdrawal again: its first answer, not 409 withdrawn")
        self.assertEqual(again.raw, gone.raw)
        self.error(withdraw("A1", 15, key=kw), 409, "idempotency_key_reuse",
                   "kw with another body")
        self.assertEqual(self.advisory(),
                         a1_record(severity=20, amended_day=13, withdrawn_day=14))
        self.day_is(14)

    def test_s4_06_an_amendment_opens_and_closes_exposures(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.1.0"))
        self.ok(a1(), 201, "A1 covers libz below 1.1.0")
        self.assertEqual(self.listed(), [], "1.1.0 is outside the published range")
        self.ok(amend("A1", 12, ranges=[rng(None, "1.2.0")], severity=85), 200, "below 1.2.0")
        first = xrow("d1", "1.1.0", 12, 42)
        self.assertEqual(self.listed(), [first], "opens on the amendment's day; 12 + 30")
        self.ok(amend("A1", 14, ranges=[rng(None, "1.1.0")]), 200, "back to below 1.1.0")
        self.assertEqual(self.listed(), [], "the amendment closes it")
        self.ok(amend("A1", 15, ranges=[rng("1.1.0", None)]), 200, "from 1.1.0 on")
        self.assertEqual(self.listed(), [xrow("d1", "1.1.0", 15, 45)],
                         "a new exposure: opened on day 15, severity still 85")
        self.assertEqual(self.listed(as_of=13), [first], "day 13: the first exposure")
        self.assertEqual(self.listed(as_of=12), [first], "day 12")
        self.assertEqual(self.listed(as_of=14), [], "day 14: closed")
        self.assertEqual(self.listed(as_of=11), [], "day 11: not yet covered")
        self.assertEqual(self.totals(), totals(15, 1, 0, 0, 3 * 85))
        self.assertEqual(self.totals(as_of=13), totals(13, 1, 0, 0, 3 * 85))
        self.assertEqual(self.totals(as_of=14), totals(14))

    def test_s4_07_amended_day_and_withdrawn_day_are_always_shown(self):
        got = self.ok(a1(), 201, "A1")
        self.assertEqual(got.json, {"advisory": a1_record()}, "a new advisory shows both null")
        self.assertEqual(self.advisory(), a1_record())
        self.ok(amend("A1", 12, severity=85), 200)
        self.ok(amend("A1", 15, severity=60), 200)
        self.assertEqual(self.advisory(), a1_record(severity=60, amended_day=15),
                         "the day of its last amendment")
        got = self.ok(flag("A1", 16), 200, "a flag on day 16")
        self.assertEqual(got.json, {"advisory": a1_record(severity=60, amended_day=15,
                                                          exploited_day=16)})


class Withdrawals(Case):
    def exposed(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)])

    def test_s4_08_a_withdrawn_advisory_exposes_nothing(self):
        self.exposed()
        got = self.ok(withdraw("A1", 14), 200, "withdrawal on day 14")
        self.assertEqual(got.json, {"advisory": a1_record(withdrawn_day=14)})
        self.assertEqual(self.advisory(), a1_record(withdrawn_day=14))
        self.assertEqual(self.listed(), [], "from then on, nothing")
        self.assertEqual(self.totals(), totals(14))
        self.assertEqual(self.listed(as_of=13), [xrow("d1", "1.0.0", 3, 33)],
                         "the day before the withdrawal")
        self.assertEqual(self.totals(as_of=13), totals(13, 1, 0, 0, 225))
        self.assertEqual(self.listed(as_of=14), [], "the withdrawal's day")
        self.assertEqual(self.totals(as_of=14), totals(14))
        self.runs("d2", 15, ("libz", "1.0.0"))
        self.assertEqual(self.listed(), [], "a later scan opens nothing")
        self.assertEqual(self.listed(T1, as_of=13), [xrow("d1", "1.0.0", 3, 33)])
        self.assertEqual(self.totals(), totals(15))

    def test_s4_09_a_withdrawal_carries_day_only(self):
        self.exposed()
        self.refused(post(WITHDRAWAL, FEED, {}), "no day")
        self.refused(withdraw("A1", 14, severity=50), "severity with a withdrawal")
        self.refused(withdraw("A1", 14, reason="x"), "an unknown field")
        self.refused(withdraw("A1", 14, ranges=[rng(None, "1.1.0")]), "ranges with a withdrawal")
        for day in ("14", -1, 14.5, None, True):
            with self.subTest(day=day):
                self.refused(withdraw("A1", day), f"day {day!r}")
        self.refused(post(WITHDRAWAL, FEED, [14]), "a body that is not an object")
        self.refused(post(WITHDRAWAL, FEED, raw=b"{"), "broken JSON")
        self.assertEqual(self.advisory(), a1_record(), "not withdrawn")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)])
        self.day_is(3)
        self.ok(withdraw("A1", 14), 200, "day only")

    def test_s4_10_a_withdrawn_advisory_takes_no_amendment_withdrawal_or_flag(self):
        self.exposed()
        self.ok(withdraw("A1", 14), 200, "withdrawal on day 14")
        gone = a1_record(withdrawn_day=14)
        refusals = {
            "an amendment": lambda: amend("A1", 20, severity=95),
            "an amendment of the ranges": lambda: amend("A1", 20, ranges=[rng(None, "9.0.0")]),
            "a second withdrawal": lambda: withdraw("A1", 20),
            "a withdrawal on its own day": lambda: withdraw("A1", 14),
            "a flag": lambda: flag("A1", 20),
            "a flag with since": lambda: flag_since("A1", 20, 10),
        }
        for why, send in refusals.items():
            with self.subTest(request=why):
                self.error(send(), 409, "withdrawn", why)
                self.assertEqual(self.advisory(), gone, f"{why} changed the record")
        self.refused(amend("A1", 20, severity=101), "the body before the state")
        self.refused(flag_since("A1", 20, 21), "a bad since before the state")
        self.error(amend("A1", 13, severity=95), 409, "stale_time", "stale_time before the state")
        self.error(flag("A1", 13), 409, "stale_time", "stale_time before the state")
        self.assertEqual(self.advisory(), gone)
        self.assertEqual(self.listed(), [], "still exposes nothing")
        self.assertEqual(self.listed(as_of=13), [xrow("d1", "1.0.0", 3, 33)],
                         "the past is as it was: severity 75, not exploited")
        self.day_is(14, "a 409 does not raise the highest day")
        self.ok(release("wren", "libz", "1.3.0", 15), 201,
                "day 15 is not stale: the refused requests of day 20 were not accepted")

    def test_s4_11_a_withdrawn_advisory_stays_known(self):
        self.exposed()
        self.ok(withdraw("A1", 14), 200, "withdrawal on day 14")
        self.assertEqual(self.status(get("/advisories/A1", OPS), 200).json,
                         {"advisory": a1_record(withdrawn_day=14)})
        self.error(a1(15), 409, "already_exists", "the id is still taken")
        self.error(accept("d1", "A1", 40, 15), 409, "not_exposed",
                   "no open exposure to a withdrawn advisory")
        self.error(accept("d1", "A1", 40, 15, token=T1), 409, "not_exposed", "the team as well")
        self.assertEqual(self.listed(T2), [])
        self.day_is(14)
