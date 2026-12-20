"""Every plan policy keeps rules 3 and 4 of §1, also when its clock stops the improving work at once."""
import os
import random
import unittest

import helpers
from app import planner, versions


def build(running, seed):
    """A small random fleet with releases, advisories and scans, through the API."""
    rnd = random.Random(seed)
    deps = [{"deployment_id": "d%d" % i, "team_id": "t1", "criticality": rnd.randint(1, 5),
             "windows": sorted(rnd.sample(range(7), rnd.randint(1, 4)))} for i in range(8)]
    doc = dict(helpers.RESET, deployments=deps)
    assert running.reset(doc)[0] == 204
    released = {}
    for package in ("alpha", "beta", "gamma"):
        released[package] = ["%d.%d.0" % (major, minor) for major in (1, 2) for minor in range(4)]
        for version in released[package]:
            assert running.post("/releases", {"day": 0, "package": package, "version": version}, "tok-feed")[0] == 201
    for n in range(9):
        package = rnd.choice(sorted(released))
        ranges = []
        for _ in range(rnd.randint(1, 2)):
            low, high = sorted(rnd.sample(range(len(released[package]) + 1), 2))
            ranges.append({"introduced": released[package][low] if low else None,
                           "fixed": released[package][high] if high < len(released[package]) else None})
        body = {"advisory_id": "A%d" % n, "package": package, "ranges": ranges,
                "severity": rnd.randint(0, 100), "likelihood": rnd.randint(0, 1000), "day": 0}
        assert running.post("/advisories", body, "tok-feed")[0] == 201
    for n in (1, 4):
        assert running.post("/advisories/A%d/exploited" % n, {"day": 0}, "tok-feed")[0] == 200
    for dep in deps:
        packages = [{"package": p, "version": rnd.choice(released[p])}
                    for p in sorted(released) if rnd.random() < 0.8]
        path = "/deployments/%s/scans" % dep["deployment_id"]
        assert running.post(path, {"day": 0, "packages": packages}, "tok-scan")[0] == 200


def check(test, state, day, slots, upgrades, label):
    """Rules 3 and 4 of §1 for one plan."""
    test.assertLessEqual(len(upgrades), slots, label)
    seen = set()
    for up in upgrades:
        dep = state.deployments[up["deployment_id"]]
        test.assertIn(day % 7, state.values_on(up["deployment_id"], day)[1], label)
        test.assertIn(up["package"], dep["packages"], label)
        test.assertIn(up["version"], state.releases[up["package"]], label)
        test.assertGreater(versions.key(up["package"], up["version"]), versions.key(up["package"], dep["packages"][up["package"]]), label)
        test.assertNotIn((up["deployment_id"], up["package"]), seen, label)
        seen.add((up["deployment_id"], up["package"]))
    if len(upgrades) == slots:
        return
    for dep_id, mine in state.open.items():
        if day % 7 not in state.values_on(dep_id, day)[1]:
            continue
        for adv_id in mine:
            package = state.advisories[adv_id]["package"]
            if (dep_id, package) in seen:
                continue
            here = versions.key(package, state.deployments[dep_id]["packages"][package])
            for version in state.releases[package]:
                closes = versions.key(package, version) > here and not versions.inside_keys(
                    versions.key(package, version), state.range_keys[adv_id])
                test.assertFalse(closes, "%s: %s/%s could still be closed by %s" % (label, dep_id, adv_id, version))


class Policies(unittest.TestCase):
    def setUp(self):
        self.running = helpers.Running()
        self.saved = os.environ.get("PLAN_CLOCK_SHARE")

    def tearDown(self):
        self.running.stop()
        if self.saved is None:
            os.environ.pop("PLAN_CLOCK_SHARE", None)
        else:
            os.environ["PLAN_CLOCK_SHARE"] = self.saved

    def test_rules_3_and_4_for_every_policy(self):
        for seed in (11, 12):
            build(self.running, seed)
            state = self.running.service.state
            for share in ("0.5", "0"):
                os.environ["PLAN_CLOCK_SHARE"] = share
                for name, policy in sorted(planner.POLICIES.items()):
                    for day in range(0, 7):
                        for slots in (0, 1, 3, 1000):
                            label = "%s seed %d day %d slots %d clock %s" % (name, seed, day, slots, share)
                            check(self, state, day, slots, policy(state, day, slots), label)

    def test_gain_takes_the_version_that_closes_both(self):
        """Two advisories on one pair: one upgrade to a version outside both, not one each."""
        running = self.running
        running.reset()
        for version in ("1.0.0", "1.1.0", "1.2.0", "1.3.0"):
            running.post("/releases", {"day": 0, "package": "libz", "version": version}, "tok-feed")
        for adv_id, fixed, severity in (("A1", "1.1.0", 90), ("A2", "1.3.0", 20)):
            running.post("/advisories", {"advisory_id": adv_id, "package": "libz", "severity": severity,
                                         "likelihood": 0, "day": 0,
                                         "ranges": [{"introduced": None, "fixed": fixed}]}, "tok-feed")
        running.post("/deployments/d1/scans", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]},
                     "tok-scan")
        state = running.service.state
        self.assertEqual(planner.POLICIES["baseline"](state, 0, 5),
                         [{"deployment_id": "d1", "package": "plain/libz", "version": "1.1.0"}])
        for name in ("gain", "ahead", "odds", "spare", "fade"):
            self.assertEqual(planner.POLICIES[name](state, 0, 5),
                             [{"deployment_id": "d1", "package": "plain/libz", "version": "1.3.0"}], name)


    def test_default_is_the_kept_policy_and_baseline_stays_selectable(self):
        saved = os.environ.pop("PLAN_POLICY", None)
        try:
            self.assertEqual(planner.policy_name(), planner.DEFAULT)
            self.assertNotEqual(planner.DEFAULT, "baseline")
            self.assertIn(planner.DEFAULT, planner.POLICIES)
            os.environ["PLAN_POLICY"] = "baseline"
            self.assertEqual(planner.policy_name(), "baseline")
            self.assertIs(planner.POLICIES["baseline"], planner.baseline)
        finally:
            if saved is None:
                os.environ.pop("PLAN_POLICY", None)
            else:
                os.environ["PLAN_POLICY"] = saved

    def test_ahead_counts_the_fix_by_day_inside_its_span(self):
        """Two pairs, one slot: the lighter exposure wins when it is about to pass its fix-by day."""
        running = self.running
        doc = dict(helpers.RESET, deployments=[
            {"deployment_id": "d1", "team_id": "t1", "criticality": 2, "windows": [0, 1, 2, 3, 4, 5, 6]},
            {"deployment_id": "d2", "team_id": "t1", "criticality": 5, "windows": [0, 1, 2, 3, 4, 5, 6]}])
        self.assertEqual(running.reset(doc)[0], 204)
        for package in ("liba", "libb"):
            for version in ("1.0.0", "1.1.0"):
                running.post("/releases", {"day": 0, "package": package, "version": version}, "tok-feed")
        # A1 severity 95: fix_by is day 7 (§9). A2 severity 39: fix_by is day 180.
        for adv_id, package, severity in (("A1", "liba", 95), ("A2", "libb", 39)):
            running.post("/advisories", {"advisory_id": adv_id, "package": package, "severity": severity,
                                         "likelihood": 0, "day": 0,
                                         "ranges": [{"introduced": None, "fixed": "1.1.0"}]}, "tok-feed")
        running.post("/deployments/d1/scans", {"day": 0, "packages": [{"package": "liba", "version": "1.0.0"}]},
                     "tok-scan")
        running.post("/deployments/d2/scans", {"day": 0, "packages": [{"package": "libb", "version": "1.0.0"}]},
                     "tok-scan")
        state = running.service.state  # d2/A2 weighs 195 a day; d1/A1 190 a day up to day 7, then 950
        first = {"baseline": "d2", "gain": "d2", "ahead": "d1"}
        for name, dep_id in first.items():
            self.assertEqual(planner.POLICIES[name](state, 5, 1)[0]["deployment_id"], dep_id, name)


    def test_wait_counts_a_window_on_a_day_with_few_slots_for_less(self):
        from app import policy_ahead
        even = [1.0] * 7
        self.assertEqual(policy_ahead.wait((1,), 0, even), 1)        # next window tomorrow
        self.assertEqual(policy_ahead.wait((0,), 0, even), 7)        # only this day of the week
        thin = [1.0, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0]                   # half the slots on day 1
        self.assertEqual(policy_ahead.wait((1, 3), 0, thin), 0.5 * 1 + 0.5 * 3)
        self.assertGreater(policy_ahead.wait((1,), 0, thin), 1)
        running = self.running
        running.reset()
        for day, slots in ((0, 30), (1, 10), (2, 30)):
            self.assertEqual(running.post("/plans", {"day": day, "slots": slots}, "tok-ops")[0], 201)
        shares = policy_ahead.slot_shares(running.service.state, 30)
        self.assertEqual(shares[:3], [1.0, 10 / 30, 1.0])
        self.assertEqual(shares[3:], [1.0] * 4)                      # not planned yet: like today

    def small(self):
        """d1 has an exposure no release closes and comes first; d2 has one that 1.1.0 closes."""
        running = self.running
        deps = [{"deployment_id": d, "team_id": "t1", "criticality": 3, "windows": list(range(7))}
                for d in ("d1", "d2")]
        self.assertEqual(running.reset(dict(helpers.RESET, deployments=deps))[0], 204)
        for package in ("stuck", "liba"):
            for version in ("1.0.0", "1.1.0"):
                body = {"day": 0, "package": package, "version": version}
                self.assertEqual(running.post("/releases", body, "tok-feed")[0], 201)
        for adv_id, package, fixed in (("A1", "stuck", None), ("A2", "liba", "1.1.0")):
            body = {"advisory_id": adv_id, "package": package, "severity": 50, "likelihood": 0, "day": 0,
                    "ranges": [{"introduced": None, "fixed": fixed}]}
            self.assertEqual(running.post("/advisories", body, "tok-feed")[0], 201)
        for dep_id, package in (("d1", "stuck"), ("d2", "liba")):
            body = {"day": 0, "packages": [{"package": package, "version": "1.0.0"}]}
            self.assertEqual(running.post("/deployments/%s/scans" % dep_id, body, "tok-scan")[0], 200)
        return running.service.state

    def test_the_clock_is_read_even_when_the_first_pair_cannot_be_closed(self):
        from app import policy_common
        state = self.small()
        scored = []

        def value(pair, left):
            scored.append(pair.dep_id)
            return 1.0
        want = [{"deployment_id": "d2", "package": "plain/liba", "version": "1.1.0"}]
        os.environ["PLAN_CLOCK_SHARE"] = "0"       # the improving work stops at once
        self.assertEqual(policy_common.choose(state, 0, 5, value), want)
        self.assertEqual(scored, [])               # every pair was finished the quick way
        os.environ["PLAN_CLOCK_SHARE"] = "0.5"
        self.assertEqual(policy_common.choose(state, 0, 5, value), want)
        self.assertEqual(scored, ["d2"])

    def test_summary_is_kept_only_until_the_next_change(self):
        from app import exposures
        state = self.small()
        first = exposures.summary(state)
        self.assertEqual((first["open_exposures"], first["exploited_open"], first["risk"]), (2, 0, 300))
        first["risk"] = -1                         # a caller's copy is its own
        self.assertEqual(exposures.summary(state)["risk"], 300)
        self.assertEqual(self.running.post("/advisories/A2/exploited", {"day": 3}, "tok-feed")[0], 200)
        state = self.running.service.state
        after = exposures.summary(state)
        self.assertEqual((after["day"], after["exploited_open"], after["risk"]), (3, 1, 150 + 1500))


if __name__ == "__main__":
    unittest.main()
