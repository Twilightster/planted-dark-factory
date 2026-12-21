"""Stage 4, "Exposures over time" and "Late scans": RULES.md S4-16 to S4-24.

Fleet G; every package is wren libz, released at 1.0.0, 1.1.0 and 1.2.0 on day 0; A1 is libz
below 1.1.0, severity 75, published on day 3. Timeline V is in RULES.md and in api.py.
"""
from __future__ import annotations

from api import (Case, FEED, OPS, T1, T2, a1, accept, amend, change, flag, freeze,
                 give_token, new_key, plan, release, running, scan, totals, withdraw, xrow,
                 yank)


def libz(version) -> list:
    return [("wren", "libz", version)]


class Moments(Case):
    def test_s4_16_same_day_requests_in_the_order_they_were_accepted(self):
        self.libz()
        self.ok(a1(), 201, "A1")
        self.runs("d1", 10, ("libz", "1.1.0"))
        self.ok(release("wren", "libz", "1.3.0", 12), 201, "a release on day 12")
        self.ok(scan("d1", 10, libz("1.0.0")), 200, "a second scan of day 10, accepted later")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 10, "1.0.0"),
                         "of two scans of one day the later accepted is the last")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 10, 40)])
        self.ok(scan("d1", 9, libz("1.2.0")), 200, "a late scan of day 9")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 10, "1.0.0"),
                         "a scan of day 9 changes nothing from day 10 on")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 10, 40)])
        self.assertEqual(self.runs_at("d1", as_of=9), running("d1", "t1", 3, 9, "1.2.0"))
        self.assertEqual(self.runs_at("d1", as_of=10), running("d1", "t1", 3, 10, "1.0.0"))
        self.assertEqual(self.runs_at("d1", as_of=8), running("d1", "t1", 3, None))
        self.assertEqual(self.listed(as_of=9), [])
        self.assertEqual(self.listed(as_of=10), [xrow("d1", "1.0.0", 10, 40)])
        self.day_is(12)

    def test_s4_17_an_advisory_covers_nothing_before_its_publication(self):
        self.libz()
        self.ok(a1(5), 201, "A1 published on day 5")
        self.ok(release("wren", "libz", "1.3.0", 8), 201, "a release on day 8")
        self.ok(scan("d1", 2, libz("1.0.0")), 200, "a late scan of day 2")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 5, 35)],
                         "the exposure starts with the advisory, on day 5")
        self.assertEqual(self.listed(as_of=4), [], "day 4: not published yet")
        self.assertEqual(self.totals(as_of=4), totals(4))
        self.assertEqual(self.listed(as_of=5), [xrow("d1", "1.0.0", 5, 35)])
        self.assertEqual(self.runs_at("d1", as_of=2), running("d1", "t1", 3, 2, "1.0.0"))
        self.assertEqual(self.runs_at("d1", as_of=1), running("d1", "t1", 3, None))
        self.ok(scan("d2", 6, libz("1.0.0")), 200, "a late scan of d2 for day 6")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 5, 35), xrow("d2", "1.0.0", 6, 36)],
                         "an exposure that starts with a late scan opens on the scan's day")
        self.assertEqual(self.listed(as_of=5), [xrow("d1", "1.0.0", 5, 35)])
        self.assertEqual(self.totals(), totals(8, 2, 0, 0, 225 + 375))

    def test_s4_18_opened_day_is_the_day_of_the_first_moment(self):
        self.libz()
        self.runs("d1", 2, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)])
        self.runs("d1", 10, ("libz", "1.0.0"))
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)], "the same exposure")
        self.ok(scan("d1", 6, libz("1.2.0")), 200, "a late scan of day 6: libz 1.2.0")
        now = [xrow("d1", "1.0.0", 10, 40)]
        self.assertEqual(self.listed(), now,
                         "the exposure of day 3 ended on day 6; the open one began on day 10")
        self.assertEqual(self.listed(as_of=5), [xrow("d1", "1.0.0", 3, 33)], "day 5")
        self.assertEqual(self.totals(as_of=5), totals(5, 1, 0, 0, 225))
        for day in (6, 9):
            self.assertEqual(self.listed(as_of=day), [], f"day {day}: d1 ran libz 1.2.0")
            self.assertEqual(self.totals(as_of=day), totals(day))
        self.assertEqual(self.listed(as_of=10), now, "day 10")
        self.ok(scan("d1", 8, libz("1.2.0")), 200, "a late scan of day 8, nothing new")
        self.ok(scan("d1", 7, libz("1.0.0")), 200, "a late scan of day 7: libz 1.0.0 again")
        self.assertEqual(self.listed(), now, "days 7 and 8 do not reach day 10")
        self.assertEqual(self.listed(as_of=7), [xrow("d1", "1.0.0", 7, 37)],
                         "day 7: an exposure of its own")
        self.assertEqual(self.listed(as_of=8), [], "day 8: closed again")
        self.assertEqual(self.listed(as_of=6), [])
        self.assertEqual(self.totals(), totals(10, 1, 0, 0, 225))

    def test_s4_19_fix_by_follows_the_severity_on_the_day_read(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1, severity 75")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)], "3 + 30")
        self.ok(amend("A1", 12, severity=95), 200, "severity 95 on day 12")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 10, overdue=True)],
                         "3 + 7, and day 12 is past it")
        self.assertEqual(self.totals(), totals(12, 1, 1, 0, 3 * 95 * 5))
        self.assertEqual(self.listed(as_of=11), [xrow("d1", "1.0.0", 3, 33)],
                         "day 11: severity 75, so 3 + 30")
        self.assertEqual(self.totals(as_of=11), totals(11, 1, 0, 0, 225))
        self.assertEqual(self.listed(as_of=10), [xrow("d1", "1.0.0", 3, 33)])
        self.assertEqual(self.listed(as_of=12), [xrow("d1", "1.0.0", 3, 10, overdue=True)])
        self.assertEqual(self.totals(as_of=12), totals(12, 1, 1, 0, 1425))
        self.ok(amend("A1", 13, severity=30), 200, "severity 30 on day 13")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 183)], "3 + 180")
        self.assertEqual(self.totals(), totals(13, 1, 0, 0, 90))
        self.assertEqual(self.totals(as_of=12), totals(12, 1, 1, 0, 1425), "day 12 as it was")
        for day, severity, fix_by in ((14, 40, 93), (15, 70, 33), (16, 90, 10)):
            self.ok(amend("A1", day, severity=severity), 200, f"severity {severity}")
            self.assertEqual(self.row("d1", "A1")["fix_by"], fix_by, f"severity {severity}")
        self.assertEqual(self.totals(), totals(16, 1, 1, 0, 3 * 90 * 5))
        self.assertEqual(self.row("d1", "A1", as_of=14)["fix_by"], 93)
        self.assertEqual(self.row("d1", "A1", as_of=13)["fix_by"], 183)

    def test_s4_20_the_past_as_it_is_known_now(self):
        self.timeline_v()
        open_now = xrow("d2", "1.0.0", 13, 20, exploited=True, accepted_until=18)
        self.assertEqual(self.listed(), [open_now], "only what holds now is open")
        self.assertEqual(self.listed(T1), [])
        self.assertEqual(self.listed(T2), [open_now])
        self.assertEqual(self.totals(), totals(16, 1, 0, 1, 0))
        self.assertEqual(self.listed(as_of=2), [])
        for day in (3, 5):
            self.assertEqual(self.listed(as_of=day), [xrow("d1", "1.0.0", 3, 33)], f"day {day}")
            self.assertEqual(self.totals(as_of=day), totals(day, 1, 0, 0, 225))
        self.assertEqual(self.listed(T1, as_of=5), [xrow("d1", "1.0.0", 3, 33)])
        self.assertEqual(self.listed(T2, as_of=5), [])
        for day in (6, 7, 9, 10, 12):
            self.assertEqual(self.listed(as_of=day), [],
                             f"day {day}: the late scan says d1 ran libz 1.2.0 from day 6")
            self.assertEqual(self.totals(as_of=day), totals(day))
        for day in (13, 15):
            self.assertEqual(self.listed(as_of=day),
                             [xrow("d2", "1.0.0", 13, 20, exploited=True)], f"day {day}")
            self.assertEqual(self.totals(as_of=day), totals(day, 1, 0, 1, 5 * 95 * 10))
        self.assertEqual(self.listed(as_of=16), [open_now])
        self.assertEqual(self.totals(as_of=16), totals(16, 1, 0, 1, 0))
        self.ok(release("wren", "libz", "1.3.0", 21), 201, "a release on day 21")
        self.assertEqual(self.listed(),
                         [xrow("d2", "1.0.0", 13, 20, exploited=True, overdue=True)],
                         "day 21: past fix_by 20 and no longer accepted")
        self.assertEqual(self.totals(), totals(21, 1, 1, 1, 5 * 95 * 10 * 5))
        self.assertEqual(self.totals(as_of=19), totals(19, 1, 0, 1, 4750))
        self.assertEqual(self.listed(as_of=19), [xrow("d2", "1.0.0", 13, 20, exploited=True)])
        self.assertEqual(self.totals(as_of=18), totals(18, 1, 0, 1, 0))
        self.assertEqual(self.listed(as_of=18), [open_now])


class LateScans(Case):
    def test_s4_21_a_scan_may_be_up_to_14_days_late_and_nothing_else(self):
        self.libz()
        self.ok(release("wren", "libz", "1.3.0", 20), 201, "the highest day is 20")
        self.ok(scan("d1", 6, []), 200, "a scan of day 6: 14 lower")
        self.error(scan("d1", 5, libz("1.0.0")), 409, "stale_time", "a scan of day 5: 15 lower")
        self.error(scan("d2", 5, libz("1.0.0")), 409, "stale_time", "also a first scan")
        self.error(scan("d2", 0, []), 409, "stale_time", "day 0")
        self.assertEqual(self.runs_at("d1", as_of=5), running("d1", "t1", 3, None),
                         "the refused scan stored nothing")
        self.assertEqual(self.runs_at("d1", as_of=6), running("d1", "t1", 3, 6))
        self.assertEqual(self.runs_at("d2"), running("d2", "t2", 5, None))
        self.ok(scan("d1", 19, libz("1.0.0")), 200, "a scan of day 19")
        self.ok(scan("d1", 20, libz("1.1.0")), 200, "a scan of day 20")
        self.ok(a1(20), 201, "A1 on day 20")
        late = {
            "a release": lambda: release("wren", "libz", "1.4.0", 19),
            "an advisory": lambda: a1(19, "A2"),
            "a flag": lambda: flag("A1", 19),
            "an amendment": lambda: amend("A1", 19, severity=5),
            "a withdrawal": lambda: withdraw("A1", 19),
            "a change": lambda: change("d1", 19, criticality=4),
            "a token": lambda: give_token(19, "new-tok", team_id="t1"),
            "a plan": lambda: plan(19, 1),
            "a yank": lambda: yank("wren", "libz", "1.2.0", 19),
            "a freeze": lambda: freeze("d1", 25, 26, 19),
            "an acceptance": lambda: accept("d1", "A1", 40, 19),
        }
        for why, send in late.items():
            with self.subTest(request=why):
                self.error(send(), 409, "stale_time", f"{why} on day 19 after day 20")
        self.day_is(20, "neither a late scan nor a refusal moves the highest day")
        self.ok(release("wren", "libz", "1.5.0", 21), 201, "the highest day is 21")
        self.error(scan("d3", 6, libz("1.0.0")), 409, "stale_time", "day 6 is now 15 lower")
        self.ok(scan("d3", 7, libz("1.0.0")), 200, "day 7 is 14 lower")
        self.day_is(21)

    def test_s4_22_a_late_scan_holds_only_until_the_later_scan(self):
        self.timeline_v()
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 10, "1.1.0"),
                         "now: what the scan of day 10 reported")
        self.assertEqual(self.runs_at("d1", T1), running("d1", "t1", 3, 10, "1.1.0"))
        self.assertEqual(self.runs_at("d1", as_of=0), running("d1", "t1", 3, None))
        self.assertEqual(self.runs_at("d1", as_of=5), running("d1", "t1", 3, 1, "1.0.0"))
        for day in (6, 9):
            self.assertEqual(self.runs_at("d1", as_of=day), running("d1", "t1", 3, 6, "1.2.0"),
                             f"day {day}: what the late scan reported")
        self.assertEqual(self.runs_at("d1", as_of=10), running("d1", "t1", 3, 10, "1.1.0"))
        self.ok(scan("d3", 6, libz("1.0.0")), 200, "a late scan of d3, never scanned before")
        self.assertEqual(self.runs_at("d3"), running("d3", "t1", 1, 6, "1.0.0"),
                         "with no later scan it is what d3 runs now")
        self.assertEqual(self.listed(deployment_id="d3"),
                         [xrow("d3", "1.0.0", 6, 13, exploited=True, overdue=True)],
                         "opened on day 6; severity 95 now, so 6 + 7; day 16 is past it")
        self.assertEqual(self.listed(deployment_id="d3", as_of=8), [xrow("d3", "1.0.0", 6, 36)],
                         "day 8: severity 75, not yet exploited")
        self.assertEqual(self.listed(as_of=5), [xrow("d1", "1.0.0", 3, 33)])
        self.day_is(16)

    def test_s4_23_last_scan_day_is_the_highest_day_among_the_scans(self):
        out = self.timeline_v()
        self.assertEqual(self.runs_at("d1")["last_scan_day"], 10, "scans of days 1, 10 and 6")
        self.assertEqual(self.runs_at("d2")["last_scan_day"], 13)
        self.assertIsNone(self.runs_at("d4")["last_scan_day"])
        self.ok(scan("d4", 16, libz("1.2.0")), 200, "d4 on day 16")
        for day, version in ((4, "1.0.0"), (9, "1.1.0")):
            self.ok(scan("d4", day, libz(version)), 200, f"d4, late, day {day}")
            self.assertEqual(self.runs_at("d4"), running("d4", "t2", 2, 16, "1.2.0"),
                             f"after the late scan of day {day}")
        self.assertEqual(self.runs_at("d4", as_of=4), running("d4", "t2", 2, 4, "1.0.0"))
        self.assertEqual(self.runs_at("d4", as_of=9), running("d4", "t2", 2, 9, "1.1.0"))
        self.assertEqual(self.runs_at("d4", as_of=15), running("d4", "t2", 2, 9, "1.1.0"))
        self.assertEqual(self.runs_at("d4", as_of=3), running("d4", "t2", 2, None))
        # reading R4-a: the answer to a late scan is the deployment record, as it is now
        self.assertEqual(out["late"].json, {"deployment": running("d1", "t1", 3, 10, "1.1.0")},
                         "the 200 of the late scan of day 6 shows d1 as it is now")

    def test_s4_24_a_late_scan_under_sections_3_4_8_and_12(self):
        self.libz()
        early = new_key()
        first = self.ok(scan("d2", 5, libz("1.0.0"), key=early), 200, "a scan of d2 on day 5")
        self.ok(release("wren", "libz", "1.3.0", 20), 201, "the highest day is 20")
        key = new_key()
        late = self.ok(scan("d1", 10, libz("1.0.0"), key=key), 200, "a late scan of day 10")
        self.day_is(20, "a late scan does not lower or raise the highest day")
        self.error(release("wren", "libz", "1.4.0", 19), 409, "stale_time",
                   "day 19 is still stale for a release")
        again = self.ok(scan("d1", 10, libz("1.0.0"), key=key), 200, "the late scan again")
        self.assertEqual(again.raw, late.raw)
        self.error(scan("d1", 10, libz("1.1.0"), key=key), 409, "idempotency_key_reuse",
                   "its key with another body")
        self.refused(scan("d1", 10, libz("1.0.0"), key=None), "no Idempotency-Key")
        self.error(scan("d1", 10, libz("9.9.9")), 409, "unknown_release", "an unknown release")
        self.refused(scan("d1", 10, libz("1.0.0") + libz("1.1.0")), "a package listed twice")
        self.refused(scan("d1", "10", libz("1.0.0")), "a day that is not an integer")
        self.error(scan("d1", 10, libz("1.0.0"), token=FEED), 403, "forbidden", "the feed")
        self.error(scan("d1", 10, libz("1.0.0"), token=OPS), 403, "forbidden", "ops")
        self.error(scan("nope", 10, libz("1.0.0")), 404, "not_found", "an unknown deployment")
        self.error(scan("nope", 5, libz("1.0.0")), 404, "not_found", "the path before the day")
        self.refused(scan("d1", 5, [("wren", "libz", "x")]), "the body before stale_time")
        again = self.ok(scan("d2", 5, libz("1.0.0"), key=early), 200,
                        "a repeat of the scan of day 5 is recognised before stale_time")
        self.assertEqual(again.raw, first.raw)
        self.error(scan("d2", 5, libz("1.0.0")), 409, "stale_time", "a new scan of day 5")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 10, "1.0.0"))
        self.assertEqual(self.runs_at("d2"), running("d2", "t2", 5, 5, "1.0.0"))
        self.assertEqual(self.runs_at("d1", T1), running("d1", "t1", 3, 10, "1.0.0"))
        self.day_is(20)
