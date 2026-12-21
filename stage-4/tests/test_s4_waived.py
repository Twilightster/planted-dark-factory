"""Stage 4 ways "mend" and "mind" (app/policy_waived.py): a free slot goes to an accepted exposure."""
import os
import unittest
from unittest import mock

from test_s2_group2 import OPS
from test_s3_group2 import Plans


class Waived(Plans):
    def accept(self, dep, adv, until, day):
        r = self.s.post("/acceptances", {"deployment_id": dep, "advisory_id": adv, "until": until, "day": day}, token=OPS)
        self.assertEqual(r[0], 201, r)

    def one_accepted(self):
        self.release("plain", "liba", "1.0.0", "1.1.0", "1.2.0")
        self.release("plain", "libb", "1.0.0", "1.1.0")
        self.advisory("A1", "plain", "liba", [(None, "1.1.0")], severity=30)
        self.advisory("A2", "plain", "libb", [(None, "1.1.0")], severity=60)
        self.scan("d1", 0, ("plain", "liba", "1.0.0"))
        self.scan("d2", 0, ("plain", "libb", "1.0.0"))
        self.accept("d1", "A1", 40, 1)

    def test_the_starting_policy_and_bundle_leave_it_off(self):
        self.one_accepted()
        for name in ("baseline", "bundle", "hold", "quick"):
            self.assertEqual(self.way(name, 2, 2), [("d2", "libb", "1.1.0")], name)

    def test_a_slot_that_would_stay_free_goes_to_it(self):
        self.one_accepted()
        for name in ("mend", "mind"):
            self.assertEqual(sorted(self.way(name, 2, 2)), [("d1", "liba", "1.1.0"), ("d2", "libb", "1.1.0")], name)
            self.assertEqual(self.way(name, 2, 1), [("d2", "libb", "1.1.0")], name)     # it takes nothing from the rest
            self.assertEqual(self.way(name, 2, 0), [], name)

    def test_after_until_every_way_lists_it(self):
        self.one_accepted()
        for name in ("baseline", "bundle", "mend"):
            self.assertEqual(len(self.way(name, 41, 2)), 2, name)

    def test_an_upgrade_that_would_open_another_exposure_is_not_added(self):
        self.one_accepted()
        self.advisory("A3", "plain", "liba", [("1.1.0", "1.2.0")], severity=90, day=1)
        self.assertEqual(self.way("mend", 2, 2), [("d2", "libb", "1.1.0")])

    def test_with_the_clock_out_the_plan_is_the_one_before(self):
        self.one_accepted()
        with mock.patch.dict(os.environ, {"PLAN_CLOCK_SHARE": "0"}):
            self.assertEqual(self.way("mend", 2, 2), [("d2", "libb", "1.1.0")])


if __name__ == "__main__":
    unittest.main()
