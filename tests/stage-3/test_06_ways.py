"""Stage 3, traps for the ways of the improvement step (fit, bundle, bridge, whole, wager and
guard, rides for sets): one small fleet per way on which a careless version of that way gives
a plan the text does not allow. Every expected plan follows from rules 3 and 4 alone ("Plans"
of spec/stage-3.md, slots as in stage 2 "Plans"), so each test holds under any policy; where
the rules leave several lawful plans, every one of them is accepted.

The sentences the traps rest on:
  rule 3  "After a deployment's upgrades in a plan are carried out together, every requirement
          of an upgraded package holds, and so does every requirement on an upgraded package."
  rule 3  "A plan upgrades only deployments whose windows include the plan's day" (§1); "On a
          day it is frozen, a plan has no upgrade of it" (stage 2).
  rule 4  "A plan's upgrades take fewer than `slots` slots only when no set of upgrades of one
          deployment, which rule 3 allows to be added to the plan together, would close an
          open exposure."
  the example  "With two slots no set fits, and the exposure may stay open." """
from __future__ import annotations

from api import advise, change, freeze, l1, plan, req, rng, ups
from test_03_plans import ExampleCase


class Fit(ExampleCase):
    """`fit` chooses among the versions rule 3 allows. A careless one asks rule 3 about each
    upgrade against the fleet as it stands, not against the plan's other upgrades of the same
    deployment, or takes the newest release."""

    def test_two_upgrades_each_allowed_alone_but_not_together(self):          # S3-19, S3-20
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("api", "1.0.0"),
                      ("api", "2.0.0", [req("libz", None, "1.1.0")]))
        self.ok(l1(), 201, "L1 on libz below 1.1.0")
        self.ok(advise("B1", "wren", "api", [rng(None, "2.0.0")]), 201, "B1 on api below 2.0.0")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        for day, slots in ((0, 1), (1, 2), (2, 1000)):
            self.assertIn(self.plan_set(plan(day, slots)),
                          (ups(("d1", "api", "2.0.0")), ups(("d1", "libz", "1.1.0"))),
                          f"slots {slots}: api 2.0.0 or libz 1.1.0, never both: carried out "
                          "together, api 2.0.0's requirement of libz below 1.1.0 does not hold")

    def test_the_newest_release_is_not_always_allowed(self):                  # S3-19
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"), ("libz", "2.0.0"),
                      ("libz", "3.0.0"), ("api", "1.0.0", [req("libz", None, "2.0.0")]))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        for day, slots in ((0, 1), (1, 1000)):
            self.assertIn(self.plan_set(plan(day, slots)),
                          (ups(("d1", "libz", "1.1.0")), ups(("d1", "libz", "1.2.0"))),
                          f"slots {slots}: libz 2.0.0 and 3.0.0 would leave api's requirement "
                          "of libz below 2.0.0 not holding")


class Bundle(ExampleCase):
    """`bundle` gives the versions of a set to every deployment the set fits, and lets a set
    compete for slots as one choice. A careless one copies the set to a deployment where rule
    3 refuses it, or to one that is frozen or outside its windows, or leaves part of a set."""

    def test_a_set_is_not_copied_to_a_deployment_it_breaks(self):             # S3-24, S3-22
        self.example()
        self.released(("tool", "1.0.0", [req("libz", None, "1.1.0")]))
        self.runs("d2", 0, ("libz", "1.0.0"), ("api", "1.0.0"), ("tool", "1.0.0"))
        self.runs("d3", 0, ("api", "1.0.0"))
        self.assertEqual(self.upgrades(plan(0, 2)), [], "two slots: the set of d1 takes three")
        for day, slots in ((1, 3), (2, 1000)):
            self.assertEqual(self.plan_set(plan(day, slots)), self.triple(),
                             f"slots {slots}: the set of d1 and nothing else: on d2 tool 1.0.0 "
                             "requires libz below 1.1.0 and has no other release; d3 does not "
                             "run libz, so api 2.0.0's requirement would not hold there")

    def test_a_set_stays_out_of_a_deployment_outside_its_windows(self):       # S3-24
        self.example(deployments=("d1", "d2"))
        self.ok(change("d2", 1, windows=[1]), 200, "d2's windows are [1] from day 1")
        self.assertEqual(self.plan_set(plan(7, 1000)), self.triple(),
                         "day 7: 7 mod 7 = 0 is not in d2's windows, however the slot is shared")
        self.assertEqual(self.plan_set(plan(8, 1000)), self.triple("d1") + self.triple("d2"),
                         "day 8: 8 mod 7 = 1; three slots of a thousand, so rule 4 asks for "
                         "the set of d2 as well")

    def test_a_set_stays_out_of_a_frozen_deployment(self):                    # S3-24
        self.example(deployments=("d1", "d2"))
        self.ok(freeze("d2", 2, 2, 0), 201, "d2 is frozen on day 2")
        self.assertEqual(self.plan_set(plan(2, 1000)), self.triple(), "day 2: d2 is frozen")
        self.assertEqual(self.plan_set(plan(3, 1000)), self.triple("d1") + self.triple("d2"),
                         "day 3: the freeze is over")

    def test_no_part_of_a_set_beside_a_single_upgrade(self):                  # S3-23, S3-25
        self.example("plain")
        self.runs("d2", 0, ("libz", "1.0.0"), ecosystem="plain")
        one = [ups(("d2", "libz", version), ecosystem="plain") for version in ("1.1.0", "2.0.0")]
        whole = self.triple(ecosystem="plain")
        self.assertIn(self.plan_set(plan(0, 3)), (whole, one[0], one[1]),
                      "three slots in plain: the set of d1, or one upgrade of d2 (the set "
                      "would then need four); never one or two upgrades of d1")
        self.assertIn(self.plan_set(plan(1, 4)), (whole + one[0], whole + one[1]),
                      "four slots in plain: the set of d1 and an upgrade of libz on d2; "
                      "anything less takes fewer than four while more can be added")


class Bridge(ExampleCase):
    """`bridge` moves today the part of a set that rule 3 allows alone. A careless one moves a
    part that is allowed only together with the rest."""

    def bridged(self):
        self.example()
        self.released(("api", "1.5.0", [req("libz", None, "2.0.0")]),
                      ("worker", "1.5.0", [req("libz", None, "2.0.0")]))

    def test_two_slots_move_only_what_rule_3_allows_alone(self):              # S3-19, S3-20, S3-23
        self.bridged()
        alone = ups(("d1", "api", "1.5.0"), ("d1", "worker", "1.5.0"))
        for day, slots in ((0, 2), (1, 1)):
            for one in self.plan_set(plan(day, slots)):
                self.assertIn(one, alone, f"slots {slots}: only api 1.5.0 and worker 1.5.0 "
                              "work with libz 1.0.0; a move of libz needs both clients moved, "
                              "and api 2.0.0 and worker 2.0.0 need libz 1.1.0")

    def test_three_slots_close_the_exposure(self):                            # S3-22
        self.bridged()
        got = self.plan_set(plan(0, 3))
        self.assertEqual([(one["package"], one["version"]) for one in got if one["package"] == "libz"],
                         [("libz", "1.1.0")], f"libz to 1.1.0 -> {got}")
        self.assertEqual([one["package"] for one in got], ["api", "libz", "worker"],
                         f"both clients move with it: three upgrades of d1 -> {got}")
        for one in got:
            self.assertIn(one["version"], ("1.1.0", "1.5.0", "2.0.0"))

    def test_after_the_bridge_one_slot_closes_it(self):                       # S3-19, S3-22
        self.bridged()
        self.runs("d1", 1, ("libz", "1.0.0"), ("api", "1.5.0"), ("worker", "1.5.0"))
        self.assertEqual(self.plan_set(plan(1, 1)), ups(("d1", "libz", "1.1.0")),
                         "one slot: libz 1.1.0 is inside both clients' ranges; libz 2.0.0 is "
                         "not, and a client at 2.0.0 needs libz 1.1.0 or newer")
        got = self.plan_set(plan(2, 1000))
        self.assertIn(ups(("d1", "libz", "1.1.0"))[0], got, "libz to 1.1.0 closes (d1,L1)")
        for one in got:
            self.assertIn(one, ups(("d1", "libz", "1.1.0"), ("d1", "api", "2.0.0"),
                                   ("d1", "worker", "2.0.0")),
                          "beside it only the clients to 2.0.0 leave every requirement holding")


class Whole(ExampleCase):
    """`whole` holds a single upgrade back when it would shut out a heavier set of the same
    deployment. A careless one holds it back when the set does not fit the day's slots."""

    def heavy_set(self):
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "2.0.0"),
                      ("api", "1.0.0", [req("libz", None, "2.0.0")]),
                      ("api", "2.0.0", [req("libz", "2.0.0", None)]))
        self.ok(l1(severity=10), 201, "L1 on libz below 1.1.0, severity 10")
        self.ok(advise("B1", "wren", "api", [rng(None, "2.0.0")], severity=95), 201,
                "B1 on api below 2.0.0, severity 95")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))

    def test_one_slot_takes_the_single_upgrade(self):                         # S3-22, S3-25
        self.heavy_set()
        self.assertEqual(self.plan_set(plan(0, 1)), ups(("d1", "libz", "1.1.0")),
                         "one slot: the set of api 2.0.0 and libz 2.0.0 takes two, so libz "
                         "1.1.0 is the one upgrade that closes an exposure; an empty plan "
                         "takes fewer than `slots` while it can be added")

    def test_two_slots_take_the_single_upgrade_or_the_set(self):              # S3-22, S3-25
        self.heavy_set()
        for day, slots in ((0, 2), (1, 1000)):
            self.assertIn(self.plan_set(plan(day, slots)),
                          (ups(("d1", "libz", "1.1.0")),
                           ups(("d1", "api", "2.0.0"), ("d1", "libz", "2.0.0"))),
                          f"slots {slots}: libz 1.1.0 alone, or api 2.0.0 with libz 2.0.0; "
                          "not nothing, and neither of the two without the other")


class Guard(ExampleCase):
    """`guard` keeps something scarce for later, and rides give a set's versions to further
    deployments. Rule 4 leaves no slot unused, and no deployment out, while a set can be added."""

    def test_every_set_that_can_be_added_is_in_the_plan(self):                # S3-22, S3-24
        self.example(deployments=("d1", "d2", "d3"))
        every = self.triple("d1") + self.triple("d2") + self.triple("d3")
        got = self.plan_set(plan(0, 3))
        self.assertTrue(got, "three slots: at least one deployment's set")
        for name in ("d1", "d2", "d3"):
            mine = [one for one in got if one["deployment_id"] == name]
            self.assertIn(mine, ([], self.triple(name)), f"{name}: the whole set or nothing")
        for day, slots in ((1, 4), (2, 1000)):
            self.assertEqual(self.plan_set(plan(day, slots)), every,
                             f"slots {slots}: the three sets take three slots together; a "
                             "plan without one of them takes fewer than `slots` while that "
                             "set can still be added")
