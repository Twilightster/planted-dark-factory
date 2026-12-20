"""Stage 3, "Plans" and "A starting policy": the third sentence of rule 3 (after a
deployment's upgrades are carried out together every requirement of and on an upgraded package
holds), the new rule 4 (sets of upgrades of one deployment), and the libz/api/worker example
with three slots and with two.

An exact plan is asserted where rules 3 and 4 leave one lawful plan, or under
PLAN_POLICY=baseline; a plan is compared as a set of upgrades."""
from __future__ import annotations

from api import BASELINE, Case, advise, l1, plan, release, req, rng, ups, yank


class ExampleCase(Case):
    """A deployment runs libz, api and worker at 1.0.0; both clients require libz below 1.1.0;
    an advisory covers libz below 1.1.0; api 2.0.0 requires libz 1.1.0 or newer; worker 2.0.0
    requires libz from 1.1.0 up to, but excluding, 2.0.0; libz 2.0.0 is released as well."""

    def example(self, ecosystem="wren", deployments=("d1",)):
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "2.0.0"),
                      ("api", "1.0.0", [req("libz", None, "1.1.0")]),
                      ("worker", "1.0.0", [req("libz", None, "1.1.0")]),
                      ("api", "2.0.0", [req("libz", "1.1.0", None)]),
                      ("worker", "2.0.0", [req("libz", "1.1.0", "2.0.0")]), ecosystem=ecosystem)
        self.ok(l1(ecosystem=ecosystem), 201, "the advisory on libz below 1.1.0")
        for deployment_id in deployments:
            self.runs(deployment_id, 0, ("libz", "1.0.0"), ("api", "1.0.0"), ("worker", "1.0.0"),
                      ecosystem=ecosystem)

    @staticmethod
    def triple(deployment_id="d1", ecosystem="wren"):
        return ups((deployment_id, "api", "2.0.0"), (deployment_id, "libz", "1.1.0"),
                   (deployment_id, "worker", "2.0.0"), ecosystem=ecosystem)


class Example(ExampleCase):
    def test_three_slots_close_the_exposure_with_the_three_upgrades(self):    # S3-22
        self.example()
        self.assertEqual(self.plan_set(plan(0, 3)), self.triple(),
                         "both clients to 2.0.0 and libz to 1.1.0, together")

    def test_four_slots_give_the_same_three_upgrades(self):                   # S3-22
        self.example()
        self.assertEqual(self.plan_set(plan(0, 4)), self.triple())

    def test_a_thousand_slots_give_the_same_three_upgrades(self):             # S3-22
        self.example()
        self.assertEqual(self.plan_set(plan(0, 1000)), self.triple())

    def test_three_slots_in_plain(self):                                      # S3-22
        self.example("plain")
        self.assertEqual(self.plan_set(plan(0, 3)), self.triple(ecosystem="plain"))

    def test_two_slots_leave_the_exposure_open(self):                         # S3-23
        self.example()
        self.assertEqual(self.upgrades(plan(0, 2)), [],
                         "no one or two of the three upgrades leave every requirement holding")
        self.assertEqual(self.row("d1", "L1")["version"], "1.0.0")

    def test_one_slot_and_no_slot(self):                                      # S3-23
        self.example()
        self.assertEqual(self.upgrades(plan(0, 1)), [])
        self.assertEqual(self.upgrades(plan(1, 0)), [])

    def test_two_slots_in_plain(self):                                        # S3-23
        self.example("plain")
        self.assertEqual(self.upgrades(plan(0, 2)), [])

    def test_two_slots_then_three_on_the_next_day(self):                      # S3-22, S3-23
        self.example()
        self.assertEqual(self.upgrades(plan(0, 2)), [])
        self.assertEqual(self.plan_set(plan(1, 3)), self.triple(),
                         "a plan changes nothing: the next day's plan starts from the same fleet")

    def test_without_libz_1_1_0_no_set_closes_it(self):                       # S3-22
        self.example()
        self.ok(yank("wren", "libz", "1.1.0", 0), 200, "libz 1.1.0 is yanked")
        self.assertEqual(self.upgrades(plan(0, 3)), [],
                         "libz 2.0.0 would break the worker's requirement")

    def test_two_deployments_share_the_three_slots(self):                     # S3-24
        self.example(deployments=("d1", "d2"))
        got = self.plan_set(plan(0, 3))
        both = sorted(self.triple("d1") + self.triple("d2"),
                      key=lambda one: (one["deployment_id"], one["package"]))
        if BASELINE:
            self.assertEqual(got, both, "the starting policy adds the set of d2, then of d1")
        else:
            self.assertIn(got, (self.triple("d1"), self.triple("d2"), both),
                          "three slots: the whole set of d1, of d2, or of both")


class RuleThree(Case):
    def test_an_upgrade_may_not_break_a_requirement_on_its_package(self):     # S3-19
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "1.1.0")]))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        self.assertEqual(self.upgrades(plan(0, 5)), [],
                         "libz 1.1.0 would leave api's requirement not holding")

    def test_an_upgrade_that_keeps_the_requirement_on_it(self):               # S3-19
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "2.0.0")]))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        self.assertEqual(self.plan_set(plan(0, 5)), ups(("d1", "libz", "1.1.0")),
                         "libz 1.1.0 is inside [-, 2.0.0)")

    def test_the_boundaries_of_the_requirement_on_the_upgraded_package(self):  # S3-19
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"),
                      ("api", "1.0.0", [req("libz", "1.0.0", "1.2.0")]))
        self.ok(l1(fixed="1.0.5"), 201, "L1 on libz below 1.0.5")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        got = self.upgrades(plan(0, 1))
        self.assertEqual(got, ups(("d1", "libz", "1.1.0")),
                         "1.1.0 is inside [1.0.0, 1.2.0); 1.2.0, the fixed bound, is not")

    def test_a_requirement_of_the_upgraded_package_must_hold(self):           # S3-20
        self.released(("app", "1.0.0"), ("app", "2.0.0", [req("libz", "2.0.0", None)]),
                      ("libz", "1.0.0"))
        self.ok(advise("P1", "wren", "app", [rng(None, "2.0.0")]), 201, "P1 on app")
        self.runs("d1", 0, ("app", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.upgrades(plan(0, 5)), [],
                         "app 2.0.0 requires libz 2.0.0 or newer; d1 runs 1.0.0")
        self.ok(release("wren", "libz", "2.0.0", 1), 201, "libz 2.0.0 on day 1")
        got = self.plan_set(plan(1, 1))
        if BASELINE:
            self.assertEqual(got, [], "one slot: the set of two does not fit")
        else:
            self.assertIn(got, ([], ups(("d1", "libz", "2.0.0"))),
                          "one slot: app 2.0.0 alone is not allowed")
        self.assertEqual(self.plan_set(plan(2, 2)),
                         ups(("d1", "app", "2.0.0"), ("d1", "libz", "2.0.0")),
                         "two slots: rule 4 asks for the set that closes (d1,P1)")

    def test_a_requirement_on_a_package_the_deployment_does_not_run(self):    # S3-20
        self.released(("app", "1.0.0"), ("app", "2.0.0", [req("ghost")]), ("ghost", "1.0.0"))
        self.ok(advise("P1", "wren", "app", [rng(None, "2.0.0")]), 201, "P1 on app")
        self.runs("d1", 0, ("app", "1.0.0"))
        self.assertEqual(self.upgrades(plan(0, 5)), [],
                         "app 2.0.0 requires ghost, which d1 does not run: it would not hold")

    def test_a_requirement_broken_between_other_packages_blocks_nothing(self):  # S3-21
        self.released(("x", "1.0.0", [req("y", "2.0.0", None)]), ("y", "1.0.0"),
                      ("libz", "1.0.0"), ("libz", "1.1.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("x", "1.0.0"), ("y", "1.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.plan_set(plan(0, 1)), ups(("d1", "libz", "1.1.0")),
                         "the third sentence speaks of upgraded packages only")

    def test_the_oldest_version_that_rule_3_allows(self):                     # S3-26
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"),
                      ("api", "1.0.0", [req("libz", "1.2.0", None)]))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        self.assertEqual(self.plan_set(plan(0, 1)), ups(("d1", "libz", "1.2.0")),
                         "1.1.0 closes L1 but leaves api's requirement not holding")

    def test_an_upgrade_of_a_client_makes_way_for_the_next(self):             # S3-19, S3-22
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "1.1.0")]), ("api", "2.0.0"))
        self.ok(l1(severity=90), 201, "L1, severity 90")
        self.ok(advise("B1", "wren", "api", [rng(None, "2.0.0")], severity=50), 201, "B1 on api")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"))
        self.assertEqual(self.plan_set(plan(0, 1)), ups(("d1", "api", "2.0.0")),
                         "one slot: libz 1.1.0 alone would break api 1.0.0's requirement")
        self.assertEqual(self.plan_set(plan(1, 2)),
                         ups(("d1", "api", "2.0.0"), ("d1", "libz", "1.1.0")),
                         "two slots: with api at 2.0.0 nothing requires libz below 1.1.0")


class PerDeployment(ExampleCase):
    """Rule 3 is judged deployment by deployment; slots as in stage 2 "Plans"."""

    def test_a_deployment_without_clients_shares_the_slot(self):              # S3-24
        self.example()
        self.runs("d2", 0, ("libz", "1.0.0"))
        got = self.plan_set(plan(0, 3))
        alone = ups(("d2", "libz", "1.1.0"))
        if BASELINE:
            self.assertEqual(got, self.triple() + alone)
        else:
            self.assertIn(got, (self.triple(), self.triple() + alone,
                                ups(("d2", "libz", "2.0.0"))),
                          "three slots: the set of d1, with or without libz 1.1.0 on d2; or "
                          "libz 2.0.0 on d2 alone, which leaves no room for the set of d1")

    def test_two_slots_reach_only_the_deployment_without_clients(self):       # S3-24
        self.example()
        self.runs("d2", 0, ("libz", "1.0.0"))
        got = self.plan_set(plan(0, 2))
        if BASELINE:
            self.assertEqual(got, ups(("d2", "libz", "1.1.0")))
        else:
            self.assertIn(got, (ups(("d2", "libz", "1.1.0")), ups(("d2", "libz", "2.0.0"))),
                          "two slots: an upgrade of libz on d2 and nothing of d1")


class Sets(Case):
    def pair(self, ecosystem="wren"):
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "1.1.0")]),
                      ("api", "2.0.0", [req("libz", "1.1.0", None)]), ecosystem=ecosystem)
        self.ok(l1(ecosystem=ecosystem), 201, "L1")
        self.runs("d2", 0, ("libz", "1.0.0"), ("api", "1.0.0"), ecosystem=ecosystem)
        self.runs("d1", 0, ("libz", "1.0.0"), ecosystem=ecosystem)

    def test_a_set_shares_a_slot_with_an_upgrade_on_another_deployment(self):  # S3-25
        self.pair()
        got = self.plan_set(plan(0, 2))
        of_d2 = ups(("d2", "api", "2.0.0"), ("d2", "libz", "1.1.0"))
        full = ups(("d1", "libz", "1.1.0")) + of_d2
        if BASELINE:
            self.assertEqual(got, full, "the walk adds d1's libz, then the set of d2: two slots")
        else:
            self.assertIn(got, (of_d2, full), "two slots: the set of d2, with or without d1")

    def test_one_slot_is_not_enough_for_the_set(self):                        # S3-25
        self.pair()
        got = self.plan_set(plan(0, 1))
        self.assertEqual(got, ups(("d1", "libz", "1.1.0")),
                         "one slot: libz 1.1.0 on d1; on d2 it would break api's requirement")

    def test_two_slots_in_plain(self):                                        # S3-25
        self.pair("plain")
        got = self.plan_set(plan(0, 2))
        of_d1 = ups(("d1", "libz", "1.1.0"), ecosystem="plain")
        if BASELINE:
            self.assertEqual(got, of_d1,
                             "d1's upgrade takes one slot, the set of d2 would take two more")
        else:
            self.assertIn(got, (of_d1, ups(("d2", "api", "2.0.0"), ("d2", "libz", "1.1.0"),
                                           ecosystem="plain")),
                          "two slots in plain: the upgrade of d1, or the set of d2")

    def test_three_slots_in_plain(self):                                      # S3-25
        self.pair("plain")
        self.assertEqual(self.plan_set(plan(0, 3)),
                         ups(("d1", "libz", "1.1.0"), ("d2", "api", "2.0.0"),
                             ("d2", "libz", "1.1.0"), ecosystem="plain"))

    def test_a_set_with_the_fewest_upgrades(self):                            # S3-27
        self.released(("libz", "1.0.0"), ("libz", "1.1.0"),
                      ("api", "1.0.0", [req("libz", None, "1.1.0")]),
                      ("api", "2.0.0", [req("libz", "1.1.0", None)]),
                      ("api", "3.0.0", [req("libz", "1.1.0", None), req("worker", "2.0.0", None)]),
                      ("worker", "1.0.0"), ("worker", "2.0.0"))
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("libz", "1.0.0"), ("api", "1.0.0"), ("worker", "1.0.0"))
        got = self.plan_set(plan(0, 3))
        two = ups(("d1", "api", "2.0.0"), ("d1", "libz", "1.1.0"))
        if BASELINE:
            self.assertEqual(got, two, "the set of two, not a set of three")
        else:
            self.assertIn(got, (two, ups(("d1", "api", "2.0.0"), ("d1", "libz", "1.1.0"),
                                         ("d1", "worker", "2.0.0")),
                                ups(("d1", "api", "3.0.0"), ("d1", "libz", "1.1.0"),
                                    ("d1", "worker", "2.0.0"))),
                          "a set that closes (d1,L1) and leaves every requirement holding")


class AfterASet(ExampleCase):
    """ "add such a set with the fewest upgrades and walk again": the example, and beside it
    tool 1.0.0 (requires nothing) and tool 2.0.0, which requires libz 1.1.0 or newer; advisory
    T1 covers tool below 2.0.0 and weighs less than L1. Alone, tool 2.0.0 leaves its own
    requirement not holding; once the three upgrades are in the plan, rule 3 allows it.

    The lawful sets of upgrades of d1 are none, the three, and the three with tool 2.0.0: a
    move of libz needs both clients moved, a move of a client or of tool needs libz moved, and
    worker 2.0.0 keeps libz below 2.0.0. So rules 3 and 4 leave one plan for every `slots`."""

    def with_tool(self):
        self.example()
        self.released(("tool", "1.0.0"), ("tool", "2.0.0", [req("libz", "1.1.0", None)]))
        self.ok(advise("T1", "wren", "tool", [rng(None, "2.0.0")], severity=10), 201, "T1 on tool")
        self.runs("d1", 1, ("libz", "1.0.0"), ("api", "1.0.0"), ("worker", "1.0.0"),
                  ("tool", "1.0.0"))
        self.assertEqual(self.row("d1", "T1")["version"], "1.0.0", "T1 is open on d1")

    @staticmethod
    def four():
        return ups(("d1", "api", "2.0.0"), ("d1", "libz", "1.1.0"), ("d1", "tool", "2.0.0"),
                   ("d1", "worker", "2.0.0"))

    def test_four_slots_add_the_single_upgrade_after_the_set(self):           # S3-25, S3-20
        self.with_tool()
        self.assertEqual(self.plan_set(plan(1, 4)), self.four(),
                         "the walk after the set adds tool 2.0.0: libz is then at 1.1.0; three "
                         "upgrades alone would take fewer than `slots` with T1 still closable")

    def test_a_thousand_slots_add_it_too(self):                               # S3-25, S3-20
        self.with_tool()
        self.assertEqual(self.plan_set(plan(1, 1000)), self.four())

    def test_three_slots_hold_the_set_and_no_more(self):                      # S3-25
        self.with_tool()
        self.assertEqual(self.plan_set(plan(1, 3)), self.triple(),
                         "tool 2.0.0 would be a fourth slot")

    def test_two_slots_hold_neither(self):                                    # S3-23, S3-25
        self.with_tool()
        self.assertEqual(self.upgrades(plan(1, 2)), [],
                         "the set needs three slots, and tool 2.0.0 alone would leave its "
                         "requirement on libz not holding")
