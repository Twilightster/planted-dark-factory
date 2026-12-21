"""The ways "fit" and "bundle" of stage 3: a set of one deployment is weighed as one choice."""
import os
import unittest
from unittest import mock

from test_s3_group1 import req
from test_s3_group2 import Plans, W

from app import load, planner


class Bundle(Plans):
    def heavy_behind_a_requirement(self):
        """d1's heavy exposure on libz closes only with app moved too; d2 and d3 each have a light one."""
        self.release(W, "libz", "1.0.0", "2.0.0")
        self.needs("app", "1.0.0", req("libz", None, "2.0.0"))
        self.needs("app", "2.0.0", req("libz", "2.0.0", None))
        self.release("plain", "liba", "1.0.0", "1.1.0")
        self.advisory("A1", W, "libz", [(None, "2.0.0")], severity=95)
        self.advisory("A2", "plain", "liba", [(None, "1.1.0")], severity=20)
        self.scan("d1", 0, (W, "libz", "1.0.0"), (W, "app", "1.0.0"))
        self.scan("d2", 0, ("plain", "liba", "1.0.0"))
        self.scan("d3", 0, ("plain", "liba", "1.0.0"))

    def test_the_starting_policy_gives_both_slots_to_single_upgrades(self):
        self.heavy_behind_a_requirement()
        self.assertEqual(self.way("baseline", 1, 2), [("d2", "liba", "1.1.0"), ("d3", "liba", "1.1.0")])

    def test_bundle_gives_them_to_the_set_that_closes_more(self):
        self.heavy_behind_a_requirement()
        self.assertEqual(sorted(self.way("bundle", 1, 2)), [("d1", "app", "2.0.0"), ("d1", "libz", "2.0.0")])
        self.assertEqual(sorted(self.way("fit", 1, 2)), [("d2", "liba", "1.1.0"), ("d3", "liba", "1.1.0")])

    def test_with_slots_for_all_every_way_closes_all(self):
        self.heavy_behind_a_requirement()
        for name in ("baseline", "fit", "bundle"):
            self.assertEqual(len(self.way(name, 1, 4)), 4, name)
            self.assertEqual(len(self.way(name, 1, 9)), 4, name)

    def test_one_slot_cannot_hold_the_set(self):
        self.heavy_behind_a_requirement()
        for name in ("fit", "bundle"):
            self.assertEqual(self.way(name, 1, 1), [("d2", "liba", "1.1.0")], name)

    def test_a_clock_that_stops_at_once_leaves_the_starting_policys_finish(self):
        self.heavy_behind_a_requirement()
        with mock.patch.dict(os.environ, {"PLAN_CLOCK_SHARE": "0"}):
            got = self.way("bundle", 1, 2)
        self.assertEqual(len(got), 2)   # rule 4: the plan is full all the same

    def test_the_default_is_the_kept_way_of_stage_4_and_baseline_is_the_starting_policy(self):
        self.assertEqual(planner.DEFAULT, "sharp")
        self.assertIn("bundle", planner.POLICIES)
        self.assertIs(planner.POLICIES["baseline"], planner.baseline)


class SlowMachine(Plans):
    """The part of a plan the clock does not cut is taken off the time left (app/load.py)."""

    heavy_behind_a_requirement = Bundle.heavy_behind_a_requirement

    def tearDown(self):
        load.forget()
        super().tearDown()

    def test_a_slow_rest_of_the_last_plans_leaves_no_improving_work(self):
        self.heavy_behind_a_requirement()
        load.plan_rest(0.6)   # more than half the answer time: the plan is the starting policy's
        self.assertEqual(self.way("bundle", 1, 2), [("d2", "liba", "1.1.0"), ("d3", "liba", "1.1.0")])

    def test_a_quick_rest_changes_nothing(self):
        self.heavy_behind_a_requirement()
        load.plan_rest(0.05)
        self.assertEqual(sorted(self.way("bundle", 1, 2)), [("d1", "app", "2.0.0"), ("d1", "libz", "2.0.0")])
        self.assertLess(load.rest(), 0.4)

    def test_only_the_last_five_plans_count(self):
        load.plan_rest(0.9)
        for _ in range(5):
            load.plan_rest(0.01)
        self.assertEqual(load.rest(), 0.01)


if __name__ == "__main__":
    unittest.main()
