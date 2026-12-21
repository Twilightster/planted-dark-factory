"""Stage 4: what lands between a late scan's day and now, and a flag refused for two reasons.

The cases the Reviewer's audit of group 2 found without a test (reviews/stage-4-audit-g2.md):
a yank and a freeze accepted between a late scan's day and the highest day, and `via` after a
late scan (RULES.md S4-18, S4-20, S4-22 with "Yanked releases", "Freezes" and "Top-level
packages"). And the order the Lead ruled for a flag that is refused for two reasons
(DECISIONS.md, S4 G1): withdrawn, then already_exploited, then before_publication.

Fleet G, every day a window; A1 is wren libz below 1.1.0, severity 75, published on day 3.
"""
from __future__ import annotations

from api import (BASELINE, Case, a1, a1_record, flag, flag_since, freeze, plan, req, running,
                 scan, totals, ups, withdraw, xrow, yank)


def libz(version) -> list:
    return [("wren", "libz", version)]


class BetweenThenAndNow(Case):
    def test_s4_22_a_yank_between_a_late_scans_day_and_now(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.ok(yank("wren", "libz", "1.1.0", 8), 200, "libz 1.1.0 yanked on day 8")
        self.ok(scan("d2", 6, libz("1.1.0")), 200, "a late scan of day 6 with the yanked release")
        self.ok(scan("d3", 6, libz("1.0.0")), 200, "a late scan of d3 for day 6")
        self.day_is(8)
        d1, d3 = xrow("d1", "1.0.0", 3, 33), xrow("d3", "1.0.0", 6, 36)
        self.assertEqual(self.listed(as_of=6), [d1, d3], "day 6: d2 runs 1.1.0, outside A1")
        self.assertEqual(self.listed(as_of=5), [d1], "day 5: before the late scans")
        self.assertEqual(self.listed(), [d1, d3])
        self.assertEqual(self.totals(), totals(8, 2, 0, 0, 3 * 75 + 1 * 75))
        self.assertEqual(self.runs_at("d2"), running("d2", "t2", 5, 6, "1.1.0"),
                         "a scan may still report a yanked release")
        self.assertEqual(self.runs_at("d2", as_of=5), running("d2", "t2", 5, None))
        found = self.plan_set(plan(10, 5), "the plan of day 10")
        must = ups(("d1", "libz", "1.2.0"), ("d3", "libz", "1.2.0"))
        for one in found:
            self.assertNotEqual(one["version"], "1.1.0", f"no plan upgrades to a yanked release: {one}")
            self.assertIn(one, must + ups(("d2", "libz", "1.2.0")), "rule 3 does not allow it")
        for one in must:
            self.assertIn(one, found, "rule 4: libz 1.2.0 closes the exposure, 1.1.0 is yanked")
        if BASELINE:
            self.assertEqual(found, must, "the starting policy")

    def test_s4_22_a_freeze_between_a_late_scans_day_and_now(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.1.0"))
        self.ok(a1(), 201, "A1: d1 runs libz 1.1.0, outside it")
        self.ok(freeze("d1", 9, 12, 8), 201, "d1 frozen from 9 to 12, set on day 8")
        self.assertEqual(self.listed(), [])
        self.ok(scan("d1", 7, libz("1.0.0")), 200, "a late scan of d1 for day 7: libz 1.0.0")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 7, "1.0.0"))
        opened = [xrow("d1", "1.0.0", 7, 37)]
        self.assertEqual(self.listed(), opened, "opened on the late scan's day, 7 + 30")
        self.assertEqual(self.listed(as_of=7), opened)
        self.assertEqual(self.listed(as_of=6), [], "day 6: d1 ran libz 1.1.0")
        self.assertEqual(self.totals(), totals(8, 1, 0, 0, 225))
        self.assertEqual(self.plan_set(plan(10, 5), "day 10"), [], "d1 is frozen on day 10")
        self.assertEqual(self.plan_set(plan(12, 5), "day 12"), [], "d1 is frozen on day 12")
        found = self.plan_set(plan(13, 5), "day 13")
        self.assertIn(found, [ups(("d1", "libz", "1.1.0")), ups(("d1", "libz", "1.2.0"))],
                      "day 13: no longer frozen, rule 4 asks for an upgrade of d1 out of A1")
        if BASELINE:
            self.assertEqual(found, ups(("d1", "libz", "1.1.0")), "the oldest that closes it")
        self.assertEqual(self.listed(), opened, "a plan changes nothing")

    def test_s4_18_s4_20_via_follows_a_late_scan_and_opened_day_stays(self):
        self.released(("libz", "1.0.0"), ("app", "1.0.0", [req("libz", None, "2.0.0")]))
        both = (("app", "1.0.0"), ("libz", "1.0.0"))
        self.runs("d1", 1, *both)
        self.ok(a1(), 201, "A1")
        self.runs("d1", 10, *both)
        by_app = dict(xrow("d1", "1.0.0", 3, 33), via=["app"])
        by_itself = xrow("d1", "1.0.0", 3, 33)
        self.assertEqual(self.listed(), [by_app], "app requires libz: app is the top-level one")
        self.ok(scan("d1", 6, libz("1.0.0")), 200, "a late scan of day 6: libz alone")
        for day in (6, 9):
            self.assertEqual(self.listed(as_of=day), [by_itself],
                             f"day {day}: libz is top-level; the exposure still began on day 3")
            self.assertEqual(self.totals(as_of=day), totals(day, 1, 0, 0, 225))
        for day in (3, 5, 10):
            self.assertEqual(self.listed(as_of=day), [by_app], f"day {day}: app and libz")
        self.assertEqual(self.listed(), [by_app], "now: what the scan of day 10 reported")
        self.assertEqual(self.listed(as_of=2), [])
        self.assertEqual(self.runs_at("d1", as_of=6), running("d1", "t1", 3, 6, "1.0.0"))
        with_app = running("d1", "t1", 3, 10, "1.0.0")
        with_app["packages"].insert(0, {"ecosystem": "wren", "package": "app", "version": "1.0.0"})
        self.assertEqual(self.runs_at("d1"), with_app)
        self.assertEqual(self.runs_at("d1", as_of=5), dict(with_app, last_scan_day=1))
        self.assertEqual(self.totals(), totals(10, 1, 0, 0, 225))


class FlagRefusedTwice(Case):
    def test_s4_10_s4_14_a_flag_refused_for_two_reasons(self):
        self.ok(a1(), 201, "A1, published on day 3")
        self.ok(a1(3, "A2"), 201, "A2, published on day 3")
        self.ok(flag("A1", 5), 200, "A1 flagged on day 5")
        self.error(flag_since("A1", 6, 1), 409, "already_exploited",
                   "exploited already and since before publication: already_exploited first")
        self.ok(withdraw("A1", 7), 200, "A1 withdrawn on day 7")
        self.ok(withdraw("A2", 7), 200, "A2 withdrawn on day 7")
        self.error(flag("A1", 8), 409, "withdrawn", "withdrawn and exploited already")
        self.error(flag_since("A1", 8, 1), 409, "withdrawn", "all three reasons")
        self.error(flag_since("A2", 8, 1), 409, "withdrawn",
                   "withdrawn and since before publication")
        self.refused(flag_since("A1", 8, 9), "the body before any of them")
        self.assertEqual(self.advisory("A1"), a1_record(exploited_day=5, withdrawn_day=7))
        self.assertEqual(self.advisory("A2"),
                         a1_record(advisory_id="A2", withdrawn_day=7))
        self.day_is(7, "a refusal does not raise the highest day")
