"""Stage 2 improvement: the ways "group", "ride", "wager" and "guard" and the freeze-aware wait."""
import os
import unittest

from test_s2_group2 import Base, FLEET, T1

from app import planner, policy_ahead, versions

WAYS = ("group", "ride", "wager", "guard")


class Ways(Base):
    def plan(self, day, slots, way):
        """The plan of one way, asked of the policy itself: a day has one stored plan."""
        got = planner.POLICIES[way](self.s.service.state, day, slots)
        return [(u["deployment_id"],) + tuple(u["package"].split("/", 1)) + (u["version"],) for u in got]

    def fleet(self):
        """d1..d3 run heron libz 1.0 with A1 open; d4 runs 1.0 of plain liba with the heavier A2 open."""
        self.release("heron", "libz", "1.0", "2.0", "3.0")
        self.release("plain", "liba", "1.0.0", "1.1.0")
        self.advisory("A1", "heron", "libz", [(None, "2.0")], severity=40)
        self.advisory("A2", "plain", "liba", [(None, "1.1.0")], severity=90)
        for dep in ("d1", "d2", "d3"):
            self.scan(dep, 0, ("heron", "libz", "1.0"))
        self.scan("d4", 0, ("plain", "liba", "1.0.0"))

    def test_one_slot_goes_to_the_version_that_serves_most(self):
        """Three light exposures on one shared slot outweigh one heavier plain exposure."""
        self.fleet()
        # per day: d4/A2 weighs 3*90 = 270; d1..d3/A1 weigh (5+4+3)*40 = 480 together
        self.assertEqual(self.plan(1, 1, "baseline")[0][0], "d1")
        self.assertEqual(self.plan(1, 1, "ahead"), [("d4", "plain", "liba", "1.1.0")])   # pair by pair: the heaviest pair
        for way in WAYS:
            got = self.plan(1, 1, way)
            self.assertEqual(sorted(got), [(d, "heron", "libz", "3.0") for d in ("d1", "d2", "d3")], way)
            self.assertEqual(self.slots_of(got), 1, way)
            both = self.plan(1, 2, way)                                                    # rule 4: the second slot is used
            self.assertEqual(self.slots_of(both), 2, way)
            self.assertIn(("d4", "plain", "liba", "1.1.0"), both, way)

    def test_a_deployment_with_nothing_open_rides_on_a_slot_already_taken(self):
        self.release("heron", "libz", "1.0", "1.5", "2.0", "3.0")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        self.scan("d1", 0, ("heron", "libz", "1.0"))
        self.scan("d2", 0, ("heron", "libz", "1.5"))                                        # nothing open
        self.scan("d3", 0, ("heron", "libz", "3.0"))                                        # already there
        self.assertEqual(self.plan(1, 1, "group"), [("d1", "heron", "libz", "3.0")])
        for way in ("ride", "wager", "guard"):
            got = self.plan(1, 1, way)
            self.assertEqual(sorted(got), [("d1", "heron", "libz", "3.0"), ("d2", "heron", "libz", "3.0")], way)
            self.assertEqual(self.slots_of(got), 1, way)

    def test_no_ride_into_an_advisory_or_for_a_frozen_or_closed_window(self):
        fleet = dict(FLEET, deployments=[dict(d, windows=[0, 1, 2] if d["deployment_id"] == "d4" else d["windows"])
                                         for d in FLEET["deployments"]])
        self.assertEqual(self.s.reset(fleet)[0], 204)
        self.release("heron", "libz", "1.0", "1.5", "2.0")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        self.advisory("A2", "heron", "libz", [("2.0", None)], severity=10)                  # 2.0 lies in A2, 1.5 does not
        self.scan("d1", 0, ("heron", "libz", "1.0"))
        self.scan("d2", 0, ("heron", "libz", "1.5"))
        got = self.plan(1, 1, "ride")
        self.assertEqual([u[0] for u in got], ["d1"])                                      # d2 would open A2 by riding
        self.assertEqual(self.s.reset(fleet)[0], 204)
        self.release("heron", "libz", "1.0", "1.5", "2.0")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        for dep in ("d1", "d2", "d3", "d4"):
            self.scan(dep, 0, ("heron", "libz", "1.0" if dep == "d1" else "1.5"))
        body = {"deployment_id": "d2", "from": 3, "until": 3, "day": 1}
        self.assertEqual(self.s.post("/freezes", body, token=T1)[0], 201)
        for way in ("ride", "guard"):
            got = self.plan(3, 1, way)                                                     # d2 frozen, d4 outside its windows
            self.assertEqual(sorted(u[0] for u in got), ["d1", "d3"], way)
        self.assertEqual(sorted(u[0] for u in self.plan(2, 1, "ride")), ["d1", "d2", "d3", "d4"])

    def test_with_slots_to_spare_a_plan_holds_only_upgrades_that_close_something(self):
        self.addCleanup(os.environ.pop, "PLAN_RIDE", None)
        self.release("heron", "libz", "1.0", "1.5", "2.0")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        self.scan("d1", 0, ("heron", "libz", "1.0"))
        self.scan("d2", 0, ("heron", "libz", "1.5"))                                       # nothing open
        both = [("d1", "heron", "libz", "2.0"), ("d2", "heron", "libz", "2.0")]
        self.assertEqual(self.plan(1, 1, "ride"), both)                                    # every slot taken: d2 rides
        self.assertEqual(self.plan(1, 3, "ride"), both[:1])                                # slots to spare: it does not
        os.environ["PLAN_RIDE"] = "always"
        self.assertEqual(self.plan(1, 3, "ride"), both)

    def test_no_ride_to_a_yanked_release(self):
        self.release("heron", "libz", "1.0", "1.5", "2.0", "3.0")
        self.advisory("A1", "heron", "libz", [(None, "1.5")], severity=40)
        self.scan("d1", 0, ("heron", "libz", "1.0"))
        self.scan("d2", 0, ("heron", "libz", "1.5"))
        self.assertEqual(self.s.post("/yanks", {"ecosystem": "heron", "package": "libz", "version": "3.0", "day": 1},
                                     token="tok-feed")[0], 200)
        for way in WAYS:
            got = self.plan(1, 1, way)
            self.assertTrue(got, way)
            for dep, _, _, version in got:
                self.assertNotEqual(version, "3.0", way)

    def test_every_way_keeps_the_rules_when_its_clock_stops_at_once(self):
        self.addCleanup(os.environ.pop, "PLAN_CLOCK_SHARE", None)
        self.fleet()
        state = self.s.service.state
        for share in ("0", "0.5"):
            os.environ["PLAN_CLOCK_SHARE"] = share
            for way in WAYS:
                for slots in (0, 1, 2, 9):
                    got = planner.POLICIES[way](state, 1, slots)
                    label = "%s clock %s slots %d" % (way, share, slots)
                    held = {(u["package"], u["version"]) if not u["package"].startswith("plain/")
                            else (u["deployment_id"], u["package"]) for u in got}
                    self.assertLessEqual(len(held), slots, label)
                    self.assertEqual(len({(u["deployment_id"], u["package"]) for u in got}), len(got), label)
                    for u in got:
                        running = state.deployments[u["deployment_id"]]["packages"][u["package"]]
                        self.assertGreater(versions.key(u["package"], u["version"]),
                                           versions.key(u["package"], running), label)
                    if slots >= 2:                                                         # rule 4: everything closable is closed
                        self.assertEqual(len(got), 4, label)
                    elif slots == 1:
                        self.assertEqual(len(held), 1, label)

    def test_the_wait_leaves_out_windows_on_frozen_days(self):
        even = [1.0] * 7
        self.assertEqual(policy_ahead.wait((1, 3), 0, even), 1)
        self.assertEqual(policy_ahead.wait((1, 3), 0, even, frozen=((1, 2),)), 3)
        self.assertEqual(policy_ahead.wait((1,), 0, even, frozen=((1, 1),)), 8)

    def test_the_default_is_a_way_of_this_stage(self):
        self.assertIn(planner.DEFAULT, planner.POLICIES)
        self.assertNotEqual(planner.DEFAULT, "baseline")


if __name__ == "__main__":
    unittest.main()
