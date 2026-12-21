"""Stage 4, plans: RULES.md S4-34 (rule 4 and accepted exposures), S4-35 (the starting policy),
S4-36 (upgrades that fail), and the plan after an amendment and a withdrawal (S4-06, S4-08).

Fleet G, every day a window. Only libz 1.0.0 and 1.1.0 are released, so the one upgrade a
deployment that runs libz 1.0.0 can get is libz 1.1.0, and a plan is fixed by rules 3 and 4
wherever rule 4 asks for every such upgrade. Where the policy has a choice, the exact plan is
asked for only under PLAN_POLICY=baseline (the starting policy).
"""
from __future__ import annotations

from api import (BASELINE, Case, T1, a1, accept, amend, plan, release, rng, running, totals, ups,
                 withdraw, xrow)

D1_UP, D2_UP = ("d1", "libz", "1.1.0"), ("d2", "libz", "1.1.0")


class Plans(Case):
    def setUp(self):
        super().setUp()
        self.libz("1.0.0", "1.1.0")

    def lawful(self, got, must, may, why):
        """The plan holds every upgrade of `must` and nothing outside `must` and `may`; under
        the starting policy it is exactly `must`."""
        found = self.plan_set(got, why)
        for one in ups(*must):
            self.assertIn(one, found, f"{why}: rule 4 asks for it")
        for one in found:
            self.assertIn(one, ups(*must, *may), f"{why}: rule 3 does not allow it")
        if BASELINE:
            self.assertEqual(found, ups(*must), f"{why}: the starting policy")

    def test_s4_34_rule_4_does_not_count_an_accepted_exposure(self):
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.ok(accept("d1", "A1", 20, 12, token=T1), 201, "(d1,A1) accepted from 12 to 20")
        self.lawful(plan(12, 5), [D2_UP], [D1_UP], "day 12, d1 accepted")
        self.lawful(plan(20, 5), [D2_UP], [D1_UP], "day 20, the last accepted day")
        got = plan(21, 5)
        self.assertEqual(self.plan_set(got), ups(D1_UP, D2_UP),
                         "day 21: the acceptance is over, rule 4 counts (d1,A1) again")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33), xrow("d2", "1.0.0", 3, 33)],
                         "a plan changes nothing")

    def test_s4_34_a_plan_may_be_empty_when_every_open_exposure_is_accepted(self):
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.ok(accept("d1", "A1", 20, 12, token=T1), 201, "(d1,A1) accepted from 12 to 20")
        self.lawful(plan(12, 5), [], [D1_UP], "day 12, the only open exposure is accepted")
        self.lawful(plan(13, 1), [], [D1_UP], "day 13, one slot")
        self.assertEqual(self.plan_set(plan(21, 1)), ups(D1_UP), "day 21: no longer accepted")

    def test_s4_34_a_second_acceptance_keeps_it_out_of_rule_4(self):
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.assertEqual(self.plan_set(plan(11, 1)), ups(D1_UP), "day 11: not yet accepted")
        self.ok(accept("d1", "A1", 12, 12, token=T1), 201, "accepted for day 12 only")
        self.lawful(plan(12, 1), [], [D1_UP], "day 12")
        self.assertEqual(self.plan_set(plan(13, 1)), ups(D1_UP), "day 13: no longer accepted")
        self.ok(accept("d1", "A1", 15, 14), 201, "accepted again from 14 to 15")
        self.lawful(plan(14, 1), [], [D1_UP], "day 14")
        self.lawful(plan(15, 1), [], [D1_UP], "day 15")
        self.assertEqual(self.plan_set(plan(16, 1)), ups(D1_UP), "day 16")

    def test_s4_35_the_starting_policy_leaves_accepted_exposures_off_the_list(self):
        if not BASELINE:
            self.skipTest("the exact plan of the starting policy: run with PLAN_POLICY=baseline")
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.ok(accept("d1", "A1", 20, 12, token=T1), 201, "(d1,A1) accepted from 12 to 20")
        self.assertEqual(self.plan_set(plan(12, 5)), ups(D2_UP), "day 12: d1 is off the list")
        self.assertEqual(self.plan_set(plan(13, 1)), ups(D2_UP), "day 13, one slot: d2")
        self.runs("d2", 14, ("libz", "1.1.0"))
        self.assertEqual(self.plan_set(plan(14, 5)), [], "d2 is fixed and d1 is accepted")
        self.assertEqual(self.plan_set(plan(20, 5)), [], "day 20 is still accepted")
        self.assertEqual(self.plan_set(plan(21, 5)), ups(D1_UP), "day 21: back on the list")

    def test_s4_06_s4_08_the_plan_follows_an_amendment_and_a_withdrawal(self):
        self.runs("d1", 1, ("libz", "1.1.0"))
        self.ok(a1(), 201, "A1: libz below 1.1.0, d1 runs 1.1.0")
        self.assertEqual(self.plan_set(plan(4, 5)), [], "nothing is open and nothing is newer")
        self.ok(release("wren", "libz", "1.2.0", 5), 201, "libz 1.2.0 on day 5")
        self.ok(amend("A1", 5, ranges=[rng(None, "1.2.0")]), 200, "A1 now: libz below 1.2.0")
        self.assertEqual(self.listed(), [xrow("d1", "1.1.0", 5, 35)], "opened by the amendment")
        self.assertEqual(self.plan_set(plan(5, 5)), ups(("d1", "libz", "1.2.0")),
                         "the plan closes the exposure the amendment opened")
        self.ok(withdraw("A1", 6), 200, "A1 withdrawn on day 6")
        self.assertEqual(self.listed(), [])
        self.lawful(plan(6, 5), [], [("d1", "libz", "1.2.0")], "nothing is open after it")

    def test_s4_36_an_upgrade_that_is_not_carried_out_is_planned_again(self):
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        still = [xrow("d1", "1.0.0", 3, 33)]
        self.assertEqual(self.plan_set(plan(4, 1)), ups(D1_UP), "the plan of day 4")
        # the team does not upgrade and the scanner has nothing to report
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 1, "1.0.0"),
                         "a plan changes nothing a deployment runs")
        self.assertEqual(self.listed(), still)
        self.assertEqual(self.plan_set(plan(5, 1)), ups(D1_UP), "the plan of day 5: again")
        self.assertEqual(self.totals(), totals(5, 1, 0, 0, 225))
        self.runs("d1", 6, ("libz", "1.0.0"))
        self.assertEqual(self.listed(), still, "a scan that reports the same: the same exposure")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 6, "1.0.0"))
        self.assertEqual(self.plan_set(plan(6, 1)), ups(D1_UP), "the plan of day 6: again")
        self.assertEqual(self.plan_set(plan(34, 1)), ups(D1_UP), "day 34, past fix_by")
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33, overdue=True)])
        self.assertEqual(self.totals(), totals(34, 1, 1, 0, 3 * 75 * 5))

    def test_s4_36_one_upgrade_of_a_plan_fails_and_the_other_does_not(self):
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")
        self.assertEqual(self.plan_set(plan(4, 5)), ups(D1_UP, D2_UP), "the plan of day 4")
        self.runs("d2", 5, ("libz", "1.1.0"))               # d2's team upgrades, d1's does not
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 3, 33)])
        self.assertEqual(self.totals(), totals(5, 1, 0, 0, 225))
        self.assertEqual(self.totals(as_of=4), totals(4, 2, 0, 0, 600))
        self.assertEqual(self.plan_set(plan(5, 5)), ups(D1_UP), "the plan of day 5: d1 again")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 1, "1.0.0"))
        self.assertEqual(self.runs_at("d2"), running("d2", "t2", 5, 5, "1.1.0"))
