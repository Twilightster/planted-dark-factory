"""Stage 4 ways "doubt", "hold", "crew" and "sure" (app/trust.py): what the service's records say of an offer."""
import types
import unittest

from test_s3_group2 import Plans

from app import planner, trust

WAYS4 = ("doubt", "hold", "crew", "sure")


def state(plans, deployments, rises):
    """Only what trust reads of a state."""
    return types.SimpleNamespace(plans=plans, deployments=deployments, rises=rises)


def offer(dep, version="1.1.0", package="plain/liba"):
    return {"deployment_id": dep, "package": package, "version": version}


def dep(team, runs, last, *scans):
    return {"team_id": team, "packages": {"plain/liba": runs}, "last_scan_day": last, "scans": [list(s) for s in scans]}


def factor_of(mode, st, today):
    trust.begin(mode)
    try:
        return trust.factors(st, today)
    finally:
        trust.end()


class Counting(unittest.TestCase):
    def test_no_way_of_this_module_no_factor(self):
        self.assertIsNone(trust.factors(state({}, {}, []), 3))
        self.assertIsNone(factor_of("bundle", state({}, {}, []), 3))

    def test_with_no_records_an_offer_counts_in_full(self):
        st = state({}, {"d1": dep("t1", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 1))}, [[0, 1]])
        for mode in WAYS4:
            self.assertEqual(factor_of(mode, st, 1)("d1", "plain/liba"), 1.0, mode)

    def late_scans(self):
        """d1..d4 were offered liba 1.1.0 on day 1 and again on day 2; each carried the first offer out,
        and its scan of day 2 came on day 3. d5 is offered on day 3, with no scan after it, and again today."""
        deployments = {}
        for at, name in enumerate(("d1", "d2", "d3", "d4")):
            deployments[name] = dep("t1", "1.1.0", 2, (0, {"plain/liba": "1.0.0"}, 1 + at),
                                    (2, {"plain/liba": "1.1.0"}, 20 + at))
        deployments["d5"] = dep("t2", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 5))
        deployments["d6"] = dep("t2", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 6))
        plans = {1: {"upgrades": [offer(d) for d in ("d1", "d2", "d3", "d4")]},
                 2: {"upgrades": [offer(d) for d in ("d1", "d2", "d3", "d4")]},
                 3: {"upgrades": [offer("d5")]}}
        return state(plans, deployments, [[0, 1], [1, 10], [2, 15], [3, 19], [4, 30]])

    def test_doubt_counts_how_second_offers_went(self):
        factor = factor_of("doubt", self.late_scans(), 4)
        # first offers: 4 of 4 shown; second offers: 0 of 4 shown, each known to run 1.1.0 by the late scan
        self.assertAlmostEqual(factor("d5", "plain/liba"), (0 + 1.0) / (4 + 1.0))
        self.assertEqual(factor("d6", "plain/liba"), 1.0)          # never offered: in full
        self.assertAlmostEqual(factor("d1", "plain/liba"), 0.2)    # its offer of day 2 stands: the scan is of day 2

    def test_hold_leaves_a_standing_offer_and_takes_it_up_again_after_the_wait(self):
        st = self.late_scans()
        self.assertEqual(factor_of("hold", st, 4)("d5", "plain/liba"), 0.0)
        self.assertEqual(factor_of("hold", st, 4)("d6", "plain/liba"), 1.0)
        self.assertEqual(factor_of("hold", st, 3 + trust.WAIT)("d5", "plain/liba"), 0.0)
        self.assertEqual(factor_of("hold", st, 4 + trust.WAIT)("d5", "plain/liba"), 1.0)   # no scan of day 4 can come now

    def test_a_scan_dated_after_the_offer_settles_it(self):
        st = self.late_scans()
        st.deployments["d5"] = dep("t2", "1.0.0", 4, (0, {"plain/liba": "1.0.0"}, 5), (4, {}, 31))
        self.assertEqual(factor_of("hold", st, 4)("d5", "plain/liba"), 1.0)                # it failed: owed again
        self.assertEqual(factor_of("doubt", st, 4)("d5", "plain/liba"), 1.0)

    def test_crew_weighs_a_team_by_its_last_days(self):
        st = self.late_scans()
        factor = factor_of("crew", st, 4)
        # t1: day 1 (weight 1/4) 4 shown of 4, day 2 (weight 1/2) 0 of 4; t2: day 3 (weight 1) 0 of 1
        self.assertAlmostEqual(factor("d1", "plain/liba"), (1.0 + 1.0) / (3.0 + 1.0))
        self.assertAlmostEqual(factor("d6", "plain/liba"), (0.0 + 1.0) / (1.0 + 1.0))
        both = factor_of("sure", st, 4)
        self.assertAlmostEqual(both("d5", "plain/liba"), 0.2 * 0.5)

    def test_quick_weighs_a_team_against_all_teams_and_forgets_fast(self):
        factor = factor_of("quick", self.late_scans(), 4)
        # weights 1/16, 1/4, 1: t1 has 0.25 shown of 1.25, t2 has 0 of 1; all teams 0.25 of 2.25
        self.assertEqual(factor("d1", "plain/liba"), 0.0)                                   # a standing offer is held
        self.assertAlmostEqual(factor("d6", "plain/liba"), (0.0 + 1.0 / 9) / 2.0 * 9)       # half the usual share
        st = self.late_scans()
        st.deployments["d7"] = dep("t1", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 7))
        self.assertEqual(factor_of("quick", st, 4)("d7", "plain/liba"), 1.0)                # t1 is above the usual share
        st.deployments["d8"] = dep("t9", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 8))
        self.assertEqual(factor_of("quick", st, 4)("d8", "plain/liba"), 1.0)                # a team with no offers yet

    def test_sharp_weighs_a_team_only_when_chance_alone_does_not_explain_it(self):
        self.assertEqual(factor_of("sharp", self.late_scans(), 4)("d6", "plain/liba"), 1.0)   # one offer tells nothing
        deployments, offers = {}, []
        for at in range(8):
            deployments["a%d" % at] = dep("t1", "1.1.0", 4, (0, {"plain/liba": "1.0.0"}, 1 + at),
                                          (4, {"plain/liba": "1.1.0"}, 40 + at))
            deployments["b%d" % at] = dep("t2", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 10 + at))
            offers += [offer("a%d" % at), offer("b%d" % at)]
        deployments["a9"] = dep("t1", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 20))
        deployments["b9"] = dep("t2", "1.0.0", 0, (0, {"plain/liba": "1.0.0"}, 21))
        st = state({3: {"upgrades": offers}}, deployments, [[0, 1], [3, 30], [4, 39]])
        factor = factor_of("sharp", st, 4)
        # all teams: 8 shown of 16; t2: 0 of 8, further below a half than two standard deviations (0.35)
        self.assertEqual(factor("a9", "plain/liba"), 1.0)
        self.assertAlmostEqual(factor("b9", "plain/liba"), (0.0 + 0.5) / (8.0 + 1.0) / 0.5)
        self.assertEqual(factor("b0", "plain/liba"), 0.0)                                   # its offer stands: held

    def test_an_older_document_without_numbers(self):
        st = self.late_scans()
        for name in st.deployments:
            st.deployments[name]["scans"] = [s[:2] for s in st.deployments[name]["scans"]]
        self.assertEqual(factor_of("sure", st, 4)("d6", "plain/liba"), 0.5)


class Offers(Plans):
    def two_pairs(self):
        self.release("plain", "liba", "1.0.0", "1.1.0")
        self.release("plain", "libb", "1.0.0", "1.1.0")
        self.advisory("A1", "plain", "liba", [(None, "1.1.0")], severity=90)
        self.advisory("A2", "plain", "libb", [(None, "1.1.0")], severity=20)
        self.scan("d1", 0, ("plain", "liba", "1.0.0"))
        self.scan("d2", 0, ("plain", "libb", "1.0.0"))

    def test_hold_gives_the_slot_to_another_pair_and_rule_4_still_holds(self):
        self.two_pairs()
        first = self.way("bundle", 1, 1)
        self.assertEqual(len(first), 1)
        self.plan(1, 1)                                             # the offer is on record; no scan follows
        self.assertEqual(self.way("bundle", 2, 1), first)
        held = self.way("hold", 2, 1)
        self.assertEqual(len(held), 1)
        self.assertNotEqual(held, first)
        self.assertEqual(len(self.way("hold", 2, 2)), 2)            # a slot would stay free: it is offered again
        for name in WAYS4:
            self.assertEqual(len(self.way(name, 2, 1)), 1, name)
            self.assertEqual(len(self.way(name, 2, 2)), 2, name)
        self.assertEqual(self.way("baseline", 2, 1), self.way("baseline", 1, 1))

    def test_after_a_scan_that_shows_no_change_the_upgrade_is_owed_again(self):
        self.two_pairs()
        first = self.way("bundle", 1, 1)
        self.plan(1, 1)
        dep_id, package, _ = first[0]
        self.scan(dep_id, 2, ("plain", package, "1.0.0"))
        self.assertEqual(self.way("hold", 2, 1), first)

    def test_the_ways_are_named_and_baseline_is_untouched(self):
        for name in WAYS4:
            self.assertIn(name, planner.POLICIES)
        self.assertIs(planner.POLICIES["baseline"], planner.baseline)


if __name__ == "__main__":
    unittest.main()
