"""Stage 3 group 2: rule 3 with requirements, the new rule 4, the starting policy, every other way."""
import unittest

from test_s3_group1 import Posting, req

from app import planner

WAYS = sorted(planner.POLICIES)
W = "wren"


class Plans(Posting):
    def way(self, name, day, slots):
        """The plan of one way, asked of the policy itself: a day has one stored plan."""
        got = planner.POLICIES[name](self.s.service.state, day, slots)
        return [(u["deployment_id"], u["package"].split("/", 1)[1], u["version"]) for u in got]

    def needs(self, package, version, *needs, eco=W):
        self.assertEqual(self.post(package, version, list(needs), eco=eco)[0], 201)

    def the_text_example(self):
        """d1 runs libz, api and worker at 1.0.0; the advisory covers libz below 1.1.0."""
        self.release(W, "libz", "1.0.0", "1.1.0", "2.0.0")
        self.needs("api", "1.0.0", req("libz", None, "1.1.0"))
        self.needs("worker", "1.0.0", req("libz", None, "1.1.0"))
        self.needs("api", "2.0.0", req("libz", "1.1.0", None))
        self.needs("worker", "2.0.0", req("libz", "1.1.0", "2.0.0"))
        self.advisory("A1", W, "libz", [(None, "1.1.0")])
        self.scan("d1", 0, (W, "libz", "1.0.0"), (W, "api", "1.0.0"), (W, "worker", "1.0.0"))

    def test_the_text_example_with_three_slots_and_with_two(self):
        self.the_text_example()
        together = [("d1", "api", "2.0.0"), ("d1", "libz", "1.1.0"), ("d1", "worker", "2.0.0")]
        for name in WAYS:
            self.assertEqual(sorted(self.way(name, 1, 3)), together, name)   # rule 4: fewer than three is not allowed
            self.assertEqual(sorted(self.way(name, 1, 9)), together, name)   # libz 2.0.0 would break the worker
            self.assertEqual(self.way(name, 1, 2), [], name)                 # no set fits: it may stay open
            self.assertEqual(self.way(name, 1, 0), [], name)

    def test_the_example_holds_after_a_restart(self):
        self.the_text_example()
        self.s.restart()
        self.assertEqual(len(self.way("baseline", 1, 3)), 3)
        self.assertEqual(len(self.plan(1, 3)), 3)

    def test_a_set_may_ride_on_slots_the_plan_has(self):
        """d2 runs the same three: with three slots both deployments move, on the same three slots."""
        self.the_text_example()
        self.scan("d2", 0, (W, "libz", "1.0.0"), (W, "api", "1.0.0"), (W, "worker", "1.0.0"))
        self.scan("d3", 0, (W, "libz", "1.0.0"))                                 # no client: libz alone is allowed
        got = self.way("baseline", 1, 3)
        self.assertEqual(len([u for u in got if u[0] in ("d1", "d2")]), 6)
        self.assertIn(("d3", "libz", "1.1.0"), got)
        self.assertEqual(self.slots_of([(d, W, p, v) for d, p, v in got]), 3)
        self.assertEqual(self.way("baseline", 1, 1), [("d3", "libz", "1.1.0")])
        for name in WAYS:
            # a way that moves d3 to libz 2.0.0 leaves two slots, and then no set of d1 or d2 fits: rule 4 is kept
            got = self.way(name, 1, 3)
            self.assertIn(("d3", "libz"), [u[:2] for u in got], name)
            self.assertIn(len([u for u in got if u[0] in ("d1", "d2")]), (0, 6), name)
            self.assertEqual([u[:2] for u in self.way(name, 1, 1)], [("d3", "libz")], name)

    def test_the_oldest_version_that_rule_3_allows(self):
        """app requires libz from 1.2.0 up to 2.0.0: 1.1.0 would close but is not allowed, 2.0.0 neither."""
        self.release(W, "libz", "1.0.0", "1.1.0", "1.2.0", "1.3.0", "2.0.0")
        self.needs("app", "1.0.0", req("libz", "1.2.0", "2.0.0"))               # does not hold now: nothing forbids that
        self.advisory("A1", W, "libz", [(None, "1.1.0")])
        self.scan("d1", 0, (W, "libz", "1.0.0"), (W, "app", "1.0.0"))
        self.assertEqual(self.way("baseline", 1, 1), [("d1", "libz", "1.2.0")])
        for name in WAYS:
            got = self.way(name, 1, 1)
            self.assertEqual(len(got), 1, name)
            self.assertIn(got[0], [("d1", "libz", "1.2.0"), ("d1", "libz", "1.3.0")], name)

    def test_a_requirement_on_a_package_that_is_not_run_does_not_hold(self):
        self.release(W, "tool", "1.0.0")
        self.needs("tool", "2.0.0", req("libq"))
        self.advisory("A1", W, "tool", [(None, "2.0.0")])
        self.scan("d1", 0, (W, "tool", "1.0.0"))
        for name in WAYS:
            self.assertEqual(self.way(name, 1, 3), [], name)
        self.release(W, "tool", "3.0.0")
        for name in WAYS:
            self.assertEqual(self.way(name, 1, 3), [("d1", "tool", "3.0.0")], name)

    def test_only_requirements_of_and_on_upgraded_packages_count(self):
        """a requires b from 5.0.0 on and b runs 1.0.0: neither is upgraded, so c may move."""
        self.release(W, "b", "1.0.0")
        self.needs("a", "1.0.0", req("b", "5.0.0", None))
        self.release(W, "c", "1.0.0", "2.0.0")
        self.advisory("A1", W, "c", [(None, "2.0.0")])
        self.scan("d1", 0, (W, "a", "1.0.0"), (W, "b", "1.0.0"), (W, "c", "1.0.0"))
        for name in WAYS:
            self.assertEqual(self.way(name, 1, 1), [("d1", "c", "2.0.0")], name)

    def walks(self):
        """d1: app 2.0.0 needs libz from 2.0.0 on; A1 on app weighs most, A2 on libz next; d2 has the light A3."""
        self.release(W, "libz", "1.0.0", "2.0.0")
        self.release(W, "app", "1.0.0")
        self.needs("app", "2.0.0", req("libz", "2.0.0", None))
        self.release("plain", "liba", "1.0.0", "1.1.0")
        self.advisory("A1", W, "app", [(None, "2.0.0")], severity=90)
        self.advisory("A2", W, "libz", [(None, "2.0.0")], severity=50)
        self.advisory("A3", "plain", "liba", [(None, "1.1.0")], severity=40)
        self.scan("d1", 0, (W, "libz", "1.0.0"), (W, "app", "1.0.0"))
        self.scan("d2", 0, ("plain", "liba", "1.0.0"))

    def test_a_walk_that_added_an_upgrade_is_followed_by_another(self):
        self.walks()
        # walk 1 passes A1 over (libz still 1.0.0), adds libz and liba; walk 2 adds app
        self.assertEqual(self.way("baseline", 1, 3),
                         [("d1", "libz", "2.0.0"), ("d2", "liba", "1.1.0"), ("d1", "app", "2.0.0")])

    def test_a_walk_goes_to_the_end_of_the_list_before_the_next(self):
        self.walks()
        self.assertEqual(self.way("baseline", 1, 2), [("d1", "libz", "2.0.0"), ("d2", "liba", "1.1.0")])
        self.assertEqual(self.way("baseline", 1, 1), [("d1", "libz", "2.0.0")])

    def test_a_set_for_the_first_exposure_a_set_closes_with_the_fewest_upgrades(self):
        """Closing A1 on libz needs app moved too; app 2.0.0 does it alone, app 3.0.0 would need core as well."""
        self.release(W, "libz", "1.0.0", "2.0.0")
        self.release(W, "core", "1.0.0", "2.0.0")
        self.needs("app", "1.0.0", req("libz", None, "2.0.0"))
        self.needs("app", "2.0.0", req("libz", "2.0.0", None))
        self.needs("app", "3.0.0", req("libz", "2.0.0", None), req("core", "2.0.0", None))
        self.advisory("A1", W, "libz", [(None, "2.0.0")])
        self.scan("d1", 0, (W, "libz", "1.0.0"), (W, "app", "1.0.0"), (W, "core", "1.0.0"))
        self.assertEqual(self.way("baseline", 1, 5), [("d1", "libz", "2.0.0"), ("d1", "app", "2.0.0")])
        self.assertEqual(self.way("baseline", 1, 1), [])

    def test_a_rider_that_would_break_a_requirement_stays(self):
        self.release("heron", "libz", "1.0", "1.5", "2.0")
        self.needs("app", "1.0", req("libz", None, "2.0"), eco="heron")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        self.scan("d1", 0, ("heron", "libz", "1.0"))
        self.scan("d2", 0, ("heron", "libz", "1.5"), ("heron", "app", "1.0"))      # nothing open
        self.assertEqual(self.way("ride", 1, 1), [("d1", "libz", "2.0")])


if __name__ == "__main__":
    unittest.main()
