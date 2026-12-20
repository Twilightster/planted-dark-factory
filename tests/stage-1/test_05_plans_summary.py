"""Group 5: plans and the summary.

RULES.md rows: S1-01, S1-03..S1-06, S1-45, S1-55..S1-59.

Rule 3 of §1 lets a plan hold any upgrade to a newer released version, so an exact plan is
asserted only where the rules leave one plan possible. Everywhere else the plan is checked
against rules 3 and 4 by `Plans.lawful`. The order of `upgrades` is not asserted.
"""
from api import FEED, OPS, Case, advise, change, flag, plan, post, release, scan

ZERO = {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0, "risk": 0}
WINDOWS = {"d1": [0, 3], "d2": [0, 1, 2, 3, 4, 5, 6], "d3": [2]}        # fleet F


def number(version):
    return tuple(int(part) for part in version.split("."))


def inside(version, ranges):
    for introduced, fixed in ranges:
        if (introduced is None or number(introduced) <= number(version)) and \
                (fixed is None or number(version) < number(fixed)):
            return True
    return False


def upgrade(deployment_id, package, version):
    return {"deployment_id": deployment_id, "package": package, "version": version}


def as_set(upgrades):
    return sorted((u["deployment_id"], u["package"], u["version"]) for u in upgrades)


class Plans(Case):
    def upgrades(self, day, slots):
        got = self.status(plan(day, slots), 201, f"plan day {day} slots {slots}")
        self.assertEqual(set(got.json), {"plan"})
        self.assertEqual(set(got.json["plan"]), {"day", "slots", "upgrades"})
        self.assertEqual((got.json["plan"]["day"], got.json["plan"]["slots"]), (day, slots))
        listed = got.json["plan"]["upgrades"]
        self.assertIsInstance(listed, list)
        for one in listed:
            self.assertEqual(set(one), {"deployment_id", "package", "version"}, one)
        return listed

    def lawful(self, listed, day, slots, runs, released, advisories, windows=WINDOWS):
        """Rules 3 and 4 of §1. `runs`: {deployment: {package: version}}; `released`:
        {package: [versions]}; `advisories`: {package: [ranges of one advisory, ...]} with
        a range as (introduced, fixed)."""
        self.assertLessEqual(len(listed), slots, "more upgrades than slots")
        seen = set()
        for one in listed:
            dep, package, version = one["deployment_id"], one["package"], one["version"]
            self.assertIn(day % 7, windows[dep], f"{dep} has no window on day {day}")
            self.assertIn(package, runs.get(dep, {}), f"{dep} does not run {package}")
            self.assertIn(version, released.get(package, []), f"{package} {version} not released")
            self.assertGreater(number(version), number(runs[dep][package]), f"not newer: {one}")
            self.assertNotIn((dep, package), seen, "two upgrades for one deployment and package")
            seen.add((dep, package))
        if len(listed) < slots:
            for dep, packages in runs.items():
                if day % 7 not in windows[dep]:
                    continue
                for package, now in packages.items():
                    if (dep, package) in seen:
                        continue
                    for ranges in advisories.get(package, []):
                        if not inside(now, ranges):
                            continue
                        for version in released.get(package, []):
                            if number(version) > number(now) and not inside(version, ranges):
                                self.fail(f"plan stops at {len(listed)} of {slots} slots, yet "
                                          f"{dep} {package} {now} -> {version} closes an exposure")


class PlanRequest(Plans):
    def test_an_empty_fleet_gives_an_empty_plan(self):                      # S1-55
        got = self.status(plan(7, 12), 201)
        self.assertEqual(got.json, {"plan": {"day": 7, "slots": 12, "upgrades": []}})

    def test_slots_from_0_to_1000(self):                                    # S1-55
        self.assertEqual(self.status(plan(0, 0), 201).json,
                         {"plan": {"day": 0, "slots": 0, "upgrades": []}})
        self.assertEqual(self.status(plan(1, 1000), 201).json,
                         {"plan": {"day": 1, "slots": 1000, "upgrades": []}})
        self.assertEqual(self.status(plan(2, 1), 201).json,
                         {"plan": {"day": 2, "slots": 1, "upgrades": []}})

    def test_refused_bodies(self):                                          # S1-55, S1-21
        bad = {
            "slots -1": {"day": 3, "slots": -1},
            "slots 1001": {"day": 3, "slots": 1001},
            "slots text": {"day": 3, "slots": "3"},
            "slots 2.5": {"day": 3, "slots": 2.5},
            "slots null": {"day": 3, "slots": None},
            "slots true": {"day": 3, "slots": True},
            "slots list": {"day": 3, "slots": [3]},
            "no slots": {"day": 3},
            "no day": {"slots": 3},
            "day -1": {"day": -1, "slots": 3},
            "day text": {"day": "3", "slots": 3},
            "day 1.5": {"day": 1.5, "slots": 3},
            "day null": {"day": None, "slots": 3},
            "day true": {"day": True, "slots": 3},
            "one field more": {"day": 3, "slots": 3, "team_id": "t1"},
            "upgrades given": {"day": 3, "slots": 3, "upgrades": []},
            "empty": {},
            "a list": [{"day": 3, "slots": 3}],
            "a text": "plan",
            "null": None,
        }
        for name, body in bad.items():
            with self.subTest(name):
                self.error(post("/plans", OPS, body), 422, "validation_failed", name)
        raws = {"slots 3.0": b'{"day": 3, "slots": 3.0}', "day 3.0": b'{"day": 3.0, "slots": 3}',
                "not json": b'{"day": 3, "slots": ', "nothing": b""}
        for name, raw in raws.items():
            with self.subTest(name):
                self.error(post("/plans", OPS, raw=raw), 422, "validation_failed", name)
        # none of them made a plan or raised the day
        self.assertEqual(self.summary(), ZERO)
        self.assertEqual(self.status(plan(3, 3), 201).json,
                         {"plan": {"day": 3, "slots": 3, "upgrades": []}})

    def test_one_plan_a_day(self):                                          # S1-56
        self.status(plan(7, 12), 201)
        self.error(plan(7, 3), 409, "already_planned")
        self.error(plan(7, 12), 409, "already_planned", "the same body under a new key")
        self.error(post("/plans", OPS, {"day": 7, "slots": 1001}), 422, "validation_failed",
                   "the body is checked before the state")
        self.status(plan(8, 3), 201)
        self.error(plan(7, 1), 409, "stale_time", "stale comes before already_planned")
        self.error(plan(8, 0), 409, "already_planned")
        self.status(plan(9, 0), 201)
        self.error(plan(9, 5), 409, "already_planned", "a plan with no slots is a plan")

    def test_a_plan_raises_the_day(self):                                   # S1-13
        self.status(plan(9, 2), 201)
        self.assertEqual(self.summary()["day"], 9)
        self.error(release("libz", "1.0.0", 8), 409, "stale_time")
        self.status(release("libz", "1.0.0", 9), 201)

    def test_a_refused_plan_raises_nothing(self):                           # S1-13
        self.status(plan(4, 2), 201)
        self.error(plan(4, 2), 409, "already_planned")
        self.error(post("/plans", OPS, {"day": 50, "slots": -1}), 422, "validation_failed")
        self.assertEqual(self.summary()["day"], 4)
        self.status(release("libz", "1.0.0", 4), 201)


class PlanRules(Plans):
    """libz 1.0.0 and 1.2.0 released, advisory A1 on libz [1.0.0, 1.2.0), severity 75."""

    A1 = [("1.0.0", "1.2.0")]

    def setUp(self):
        super().setUp()
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(release("libz", "1.2.0", 0), 201)
        self.status(advise("A1", 0), 201)

    def test_a_plan_changes_nothing_a_deployment_runs(self):                # S1-01, S1-58
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)
        before = self.deployment("d1")
        self.assertEqual(self.upgrades(0, 1), [upgrade("d1", "libz", "1.2.0")])
        self.assertEqual(self.deployment("d1"), before)
        self.assertEqual(before["packages"], [{"package": "libz", "version": "1.0.0"}])
        self.assertEqual(before["last_scan_day"], 0)
        listed = self.open_exposures()
        self.assertEqual([(e["deployment_id"], e["advisory_id"], e["version"], e["opened_day"],
                           e["fix_by"]) for e in listed], [("d1", "A1", "1.0.0", 0, 30)])
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 225})
        self.status(scan("d1", 1, {"libz": "1.2.0"}), 200)       # the team carried it out
        self.assertEqual(self.open_exposures(), [])
        self.assertEqual(self.upgrades(1, 5), [], "nothing newer than 1.2.0 is released")

    def test_only_inside_a_window(self):                                    # S1-03
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)       # windows [0, 3]
        self.status(scan("d3", 0, {"libz": "1.0.0"}), 200)       # windows [2]
        self.assertEqual(self.upgrades(8, 5), [], "8 mod 7 = 1")
        self.assertEqual(self.upgrades(9, 5), [upgrade("d3", "libz", "1.2.0")], "9 mod 7 = 2")
        self.assertEqual(self.upgrades(10, 5), [upgrade("d1", "libz", "1.2.0")], "10 mod 7 = 3")
        self.assertEqual(self.upgrades(11, 5), [], "11 mod 7 = 4")
        self.assertEqual(self.upgrades(14, 5), [upgrade("d1", "libz", "1.2.0")],
                         "14 mod 7 = 0, and the plan of day 10 changed nothing d1 runs")
        self.assertEqual(self.upgrades(163, 5), [upgrade("d3", "libz", "1.2.0")], "163 mod 7 = 2")

    def test_only_to_a_newer_released_version(self):                        # S1-04
        self.status(release("libq", "0.9.0", 0), 201)
        self.status(release("libq", "1.0.0", 0), 201)
        self.status(advise("AQ", 0, package="libq", ranges=[{"introduced": None, "fixed": None}]),
                    201)
        self.status(scan("d2", 0, {"libq": "1.0.0"}), 200)
        self.assertEqual(len(self.open_exposures()), 1)
        self.assertEqual(self.upgrades(0, 3), [], "0.9.0 is older; d2 does not run libz")
        self.status(release("libq", "1.0.1", 1), 201)            # newer, still inside AQ
        listed = self.upgrades(1, 3)
        self.lawful(listed, 1, 3, {"d2": {"libq": "1.0.0"}}, {"libq": ["0.9.0", "1.0.0", "1.0.1"],
                                                               "libz": ["1.0.0", "1.2.0"]},
                    {"libq": [[(None, None)]], "libz": [self.A1]})
        self.assertIn(as_set(listed), ([], [("d2", "libq", "1.0.1")]))

    def test_versions_are_compared_as_numbers(self):                        # S1-04, S1-15
        for version in ("1.9.0", "1.10.0", "2.0.0"):
            self.status(release("num", version, 0), 201)
        self.status(advise("N1", 0, package="num",
                           ranges=[{"introduced": "1.10.0", "fixed": "2.0.0"}]), 201)
        self.status(scan("d2", 0, {"num": "1.10.0"}), 200)
        # 1.9.0 is older than 1.10.0; 2.0.0 is the one newer release, and it closes N1
        self.assertEqual(self.upgrades(0, 4), [upgrade("d2", "num", "2.0.0")])

    def test_one_upgrade_for_a_deployment_and_package(self):                # S1-05
        self.status(release("libz", "1.3.0", 0), 201)
        self.status(advise("A2", 0, ranges=[{"introduced": "1.0.0", "fixed": "1.3.0"}],
                           severity=50), 201)
        self.status(scan("d2", 0, {"libz": "1.0.0"}), 200)
        self.assertEqual(len(self.open_exposures()), 2)
        listed = self.upgrades(0, 2)
        self.assertEqual(len(listed), 1, "one deployment and package, two exposures")
        self.assertEqual((listed[0]["deployment_id"], listed[0]["package"]), ("d2", "libz"))
        self.assertIn(listed[0]["version"], ("1.2.0", "1.3.0"))
        self.assertEqual(self.upgrades(1, 0), [], "no slots")

    def test_slots_are_used_while_an_upgrade_closes_something(self):        # S1-05, S1-06
        runs = {one: {"libz": "1.0.0"} for one in ("d1", "d2", "d3")}
        released, advisories = {"libz": ["1.0.0", "1.2.0"]}, {"libz": [self.A1]}
        for one in runs:
            self.status(scan(one, 0, {"libz": "1.0.0"}), 200)
        listed = self.upgrades(0, 1)
        self.lawful(listed, 0, 1, runs, released, advisories)
        self.assertEqual(len(listed), 1)
        self.assertIn(as_set(listed), ([("d1", "libz", "1.2.0")], [("d2", "libz", "1.2.0")]))
        listed = self.upgrades(3, 5)
        self.assertEqual(as_set(listed), [("d1", "libz", "1.2.0"), ("d2", "libz", "1.2.0")])
        self.assertEqual(self.upgrades(4, 1), [upgrade("d2", "libz", "1.2.0")], "4: only d2")
        listed = self.upgrades(9, 5)
        self.assertEqual(as_set(listed), [("d2", "libz", "1.2.0"), ("d3", "libz", "1.2.0")])
        listed = self.upgrades(10, 2)
        self.assertEqual(as_set(listed), [("d1", "libz", "1.2.0"), ("d2", "libz", "1.2.0")])
        self.assertEqual(self.upgrades(11, 0), [])
        self.assertEqual(len(self.open_exposures()), 3, "the plans closed nothing")

    def test_two_packages_on_one_deployment(self):                          # S1-05, S1-06
        self.status(release("libq", "1.0.0", 0), 201)
        self.status(release("libq", "2.0.0", 0), 201)
        self.status(advise("AQ", 0, package="libq",
                           ranges=[{"introduced": None, "fixed": "2.0.0"}]), 201)
        self.status(scan("d2", 0, {"libz": "1.0.0", "libq": "1.0.0"}), 200)
        listed = self.upgrades(0, 1)
        self.assertEqual(len(listed), 1)
        self.assertIn(as_set(listed), ([("d2", "libq", "2.0.0")], [("d2", "libz", "1.2.0")]))
        listed = self.upgrades(1, 2)
        self.assertEqual(as_set(listed), [("d2", "libq", "2.0.0"), ("d2", "libz", "1.2.0")])
        listed = self.upgrades(2, 1000)
        self.assertEqual(as_set(listed), [("d2", "libq", "2.0.0"), ("d2", "libz", "1.2.0")])

    def test_an_upgrade_closes_when_no_range_holds_the_version(self):       # S1-57
        ranges = [{"introduced": "1.0.0", "fixed": "1.2.0"}, {"introduced": "1.3.0", "fixed": "1.5.0"}]
        both = [("1.0.0", "1.2.0"), ("1.3.0", "1.5.0")]
        self.status(release("mr", "1.0.0", 0), 201)
        self.status(release("mr", "1.3.0", 0), 201)
        self.status(advise("A3", 0, package="mr", ranges=ranges), 201)
        self.status(scan("d2", 0, {"mr": "1.0.0"}), 200)
        runs, advisories = {"d2": {"mr": "1.0.0"}}, {"mr": [both]}
        listed = self.upgrades(0, 2)                 # 1.3.0 is inside the second range
        self.lawful(listed, 0, 2, runs, {"mr": ["1.0.0", "1.3.0"]}, advisories)
        self.assertIn(as_set(listed), ([], [("d2", "mr", "1.3.0")]))
        self.status(release("mr", "1.5.0", 1), 201)  # outside both
        listed = self.upgrades(1, 2)
        self.lawful(listed, 1, 2, runs, {"mr": ["1.0.0", "1.3.0", "1.5.0"]}, advisories)
        self.assertEqual(len(listed), 1, "1.5.0 closes A3, so the plan may not be empty")
        self.assertEqual((listed[0]["deployment_id"], listed[0]["package"]), ("d2", "mr"))
        self.assertIn(listed[0]["version"], ("1.3.0", "1.5.0"))

    def test_between_two_ranges_closes(self):                               # S1-57
        ranges = [{"introduced": "1.0.0", "fixed": "1.1.0"}, {"introduced": "1.3.0", "fixed": None}]
        self.status(release("mr", "1.0.0", 0), 201)
        self.status(release("mr", "1.2.0", 0), 201)
        self.status(advise("A3", 0, package="mr", ranges=ranges), 201)
        self.status(scan("d2", 0, {"mr": "1.0.0"}), 200)
        self.assertEqual(self.upgrades(0, 2), [upgrade("d2", "mr", "1.2.0")])

    def test_an_unexposed_deployment_needs_no_upgrade(self):                # S1-06
        self.status(scan("d2", 0, {"libz": "1.2.0"}), 200)       # outside A1
        self.status(release("libz", "3.0.0", 1), 201)
        listed = self.upgrades(1, 3)
        self.lawful(listed, 1, 3, {"d2": {"libz": "1.2.0"}}, {"libz": ["1.0.0", "1.2.0", "3.0.0"]},
                    {"libz": [self.A1]})
        self.assertIn(as_set(listed), ([], [("d2", "libz", "3.0.0")]))

    def test_a_change_moves_the_windows_of_later_plans(self):               # S1-45
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)       # criticality 3, windows [0, 3]
        self.assertEqual(self.summary()["risk"], 225)
        self.status(change("d1", 1, criticality=5), 200)
        self.assertEqual(self.summary(), {"day": 1, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 375})
        self.status(change("d1", 1, windows=[1]), 200)
        self.assertEqual(self.summary()["risk"], 375, "the criticality stays 5")
        self.assertEqual(self.upgrades(1, 1), [upgrade("d1", "libz", "1.2.0")], "1 is a window now")
        self.assertEqual(self.upgrades(3, 1), [], "3 is a window no more")
        self.assertEqual(self.upgrades(8, 1), [upgrade("d1", "libz", "1.2.0")], "8 mod 7 = 1")


class Summary(Case):
    def test_an_empty_fleet(self):                                          # S1-59
        self.assertEqual(self.summary(), ZERO)

    def test_weight_steps(self):                                            # S1-59 HR
        for package in ("libz", "libq"):
            self.status(release(package, "1.0.0", 0), 201)
        self.status(advise("A95", 0, severity=95), 201)
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)       # criticality 3, fix_by 7
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 285})
        self.status(flag("A95", 5), 200)
        self.assertEqual(self.summary(), {"day": 5, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 1, "risk": 2850})
        self.status(release("libz", "7.0.0", 7), 201)
        self.assertEqual(self.summary(), {"day": 7, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 1, "risk": 2850})
        self.status(release("libz", "8.0.0", 8), 201)
        self.assertEqual(self.summary(), {"day": 8, "open_exposures": 1, "overdue": 1,
                                          "exploited_open": 1, "risk": 14250})
        self.status(advise("B40", 8, package="libq", severity=40,
                           ranges=[{"introduced": None, "fixed": None}]), 201)
        self.status(scan("d2", 8, {"libq": "1.0.0"}), 200)       # criticality 5, fix_by 98
        self.assertEqual(self.summary(), {"day": 8, "open_exposures": 2, "overdue": 1,
                                          "exploited_open": 1, "risk": 14450})
        self.status(scan("d1", 9, []), 200)                      # d1/A95 closes
        self.assertEqual(self.summary(), {"day": 9, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 200})

    def test_overdue_without_exploited(self):                               # S1-59
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)                        # severity 75: + 30
        self.status(scan("d2", 0, {"libz": "1.0.0"}), 200)       # criticality 5
        self.status(scan("d3", 2, {"libz": "1.0.0"}), 200)       # criticality 1, fix_by 32
        self.assertEqual(self.summary(), {"day": 2, "open_exposures": 2, "overdue": 0,
                                          "exploited_open": 0, "risk": 450})
        self.status(release("libz", "2.0.0", 30), 201)
        self.assertEqual(self.summary(), {"day": 30, "open_exposures": 2, "overdue": 0,
                                          "exploited_open": 0, "risk": 450})
        self.status(release("libz", "2.0.1", 31), 201)           # d2 is past 30, d3 not past 32
        self.assertEqual(self.summary(), {"day": 31, "open_exposures": 2, "overdue": 1,
                                          "exploited_open": 0, "risk": 1950})
        self.status(release("libz", "2.0.2", 33), 201)
        self.assertEqual(self.summary(), {"day": 33, "open_exposures": 2, "overdue": 2,
                                          "exploited_open": 0, "risk": 2250})
        self.status(flag("A1", 33), 200)
        self.assertEqual(self.summary(), {"day": 33, "open_exposures": 2, "overdue": 2,
                                          "exploited_open": 2, "risk": 22500})

    def test_severity_0_weighs_nothing(self):                               # S1-59
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A0", 0, severity=0), 201)
        self.status(scan("d2", 0, {"libz": "1.0.0"}), 200)
        self.status(flag("A0", 1), 200)
        self.assertEqual(self.summary(), {"day": 1, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 1, "risk": 0})

    def test_the_criticality_of_the_day(self):                              # S1-45, S1-59
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)       # 3 x 75
        self.assertEqual(self.summary()["risk"], 225)
        self.status(change("d1", 4, criticality=1), 200)
        self.assertEqual(self.summary(), {"day": 4, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 75})
        self.status(change("d1", 4, windows=[6]), 200)
        self.assertEqual(self.summary()["risk"], 75)
        self.status(change("d1", 5, criticality=5, windows=[0]), 200)
        self.assertEqual(self.summary(), {"day": 5, "open_exposures": 1, "overdue": 0,
                                          "exploited_open": 0, "risk": 375})

    def test_the_day_is_the_highest_accepted(self):                         # S1-13, S1-59
        self.status(release("libz", "1.0.0", 6), 201)
        self.assertEqual(self.summary(), {**ZERO, "day": 6})
        self.error(release("libz", "1.0.0", 20), 409, "already_released")
        self.error(release("libz", "1.0.1", 5), 409, "stale_time")
        self.error(post("/releases", FEED, {"package": "libz", "version": "1", "day": 30}), 422,
                   "validation_failed")
        self.assertEqual(self.summary(), {**ZERO, "day": 6})
        self.status(release("libz", "1.0.1", 6), 201)
        self.assertEqual(self.summary(), {**ZERO, "day": 6})


if __name__ == "__main__":
    import unittest
    unittest.main()
